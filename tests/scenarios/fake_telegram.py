# ruff: noqa: N802  # handler names mirror Bot API method names (_api_sendMessage)
"""A fake Bot API behind PTB's request layer: records every call and keeps message state."""

import itertools
import json
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any
from urllib.parse import unquote

from telegram.request import BaseRequest, RequestData

BOT_USER = {"id": 999, "is_bot": True, "first_name": "Totem", "username": "test_team_bot"}


@dataclass
class Call:
    method: str
    params: dict[str, Any]


@dataclass
class Sent:
    """A message the bot sent, as Telegram stores it (edits update it in place)."""

    chat_id: int
    message_id: int
    thread_id: int | None
    text: str
    reply_markup: dict[str, Any] | None = None
    poll: dict[str, Any] | None = None
    reply_to: int | None = None
    document: str | None = None
    history: list[str] = field(default_factory=list)

    def buttons(self) -> list[dict[str, Any]]:
        rows = (self.reply_markup or {}).get("inline_keyboard", [])
        return [b for row in rows for b in row]

    def labels(self) -> list[str]:
        return [b["text"] for b in self.buttons()]


class UnknownMethodError(AssertionError):
    pass


def _jsonable(value: Any) -> Any:
    """Parameters may still hold PTB objects; normalise them to plain JSON."""
    return json.loads(json.dumps(value, default=lambda o: o.to_dict()))


class FakeTelegram(BaseRequest):
    def __init__(self, clock: Callable[[], int], chats: dict[int, dict[str, Any]]) -> None:
        self.clock = clock
        self.chats = chats  # chat_id -> chat JSON, needed to build Message objects
        self.admins: list[dict[str, Any]] = []
        self.join_requests: set[int] = set()  # user ids waiting for approval
        self.approved: list[int] = []
        self.pinned: set[tuple[int, int]] = set()  # (chat_id, message_id)
        self.files: dict[str, bytes] = {}  # file_id -> content, served by getFile + download
        self.calls: list[Call] = []
        # PTB wraps request errors (and the bot may catch them): the fixture checks this list.
        self.unknown: list[Call] = []
        self.messages: dict[tuple[int, int], Sent] = {}
        self._ids = itertools.count(1000)
        self._poll_ids = itertools.count(1)

    # --- BaseRequest ----------------------------------------------------------------

    @property
    def read_timeout(self) -> float | None:
        return None

    async def initialize(self) -> None:
        return None

    async def shutdown(self) -> None:
        return None

    async def do_request(
        self,
        url: str,
        method: str,
        request_data: RequestData | None = None,
        read_timeout: Any = None,
        write_timeout: Any = None,
        connect_timeout: Any = None,
        pool_timeout: Any = None,
    ) -> tuple[int, bytes]:
        if "/file/bot" in url:  # file download after getFile; file_path is the file id
            return 200, self.files[unquote(url.rsplit("/", 1)[-1])]
        api_method = url.rsplit("/", 1)[-1]
        params = _jsonable(request_data.parameters) if request_data else {}
        self.calls.append(Call(api_method, params))
        handler = getattr(self, f"_api_{api_method}", None)
        if handler is None:
            self.unknown.append(self.calls[-1])
            raise UnknownMethodError(f"FakeTelegram has no handler for {api_method}: {params}")
        try:
            result = handler(params)
        except _ApiError as err:
            body = {"ok": False, "error_code": 400, "description": err.description}
            return 400, json.dumps(body).encode()
        return 200, json.dumps({"ok": True, "result": result}).encode()

    # --- helpers for tests --------------------------------------------------------------

    def new_message_id(self) -> int:
        return next(self._ids)

    def sent(
        self, chat_id: int, thread_id: int | None = None, *, any_thread: bool = False
    ) -> list[Sent]:
        return [
            m
            for (c, _), m in sorted(self.messages.items())
            if c == chat_id and (any_thread or m.thread_id == thread_id)
        ]

    def last(self, chat_id: int, thread_id: int | None = None) -> Sent:
        sent = self.sent(chat_id, thread_id)
        assert sent, f"no message in chat {chat_id} thread {thread_id}"
        return sent[-1]

    def calls_of(self, method: str) -> list[Call]:
        return [c for c in self.calls if c.method == method]

    def alerts(self) -> list[str]:
        return [c.params.get("text", "") for c in self.calls_of("answerCallbackQuery")]

    def message_json(self, m: Sent) -> dict[str, Any]:
        data: dict[str, Any] = {
            "message_id": m.message_id,
            "date": self.clock(),
            "chat": self.chats[m.chat_id],
            "from": BOT_USER,
        }
        if m.poll is not None:
            data["poll"] = m.poll
        else:
            data["text"] = m.text
        if m.thread_id is not None:
            data["message_thread_id"] = m.thread_id
            data["is_topic_message"] = True
        if m.reply_markup:
            data["reply_markup"] = m.reply_markup
        return data

    # --- Bot API methods ------------------------------------------------------------------

    def _store(self, params: dict[str, Any], text: str, poll: dict[str, Any] | None = None) -> Sent:
        chat_id = int(params["chat_id"])
        assert chat_id in self.chats, f"bot wrote to unknown chat {chat_id}"
        reply = params.get("reply_parameters") or {}
        m = Sent(
            chat_id=chat_id,
            message_id=self.new_message_id(),
            thread_id=params.get("message_thread_id"),
            text=text,
            reply_markup=params.get("reply_markup"),
            poll=poll,
            reply_to=reply.get("message_id") or params.get("reply_to_message_id"),
        )
        self.messages[(chat_id, m.message_id)] = m
        return m

    def _api_getMe(self, params: dict[str, Any]) -> dict[str, Any]:
        return {**BOT_USER, "can_join_groups": True, "can_read_all_group_messages": True,
                "supports_inline_queries": False}  # fmt: skip

    def _api_sendMessage(self, params: dict[str, Any]) -> dict[str, Any]:
        return self.message_json(self._store(params, params["text"]))

    def _api_sendPoll(self, params: dict[str, Any]) -> dict[str, Any]:
        options = [o["text"] if isinstance(o, dict) else o for o in params["options"]]
        poll = {
            "id": f"poll{next(self._poll_ids)}",
            "question": params["question"],
            "options": [
                {"text": o, "voter_count": 0, "persistent_id": str(i)}
                for i, o in enumerate(options)
            ],
            "total_voter_count": 0,
            "is_closed": False,
            "is_anonymous": params.get("is_anonymous", True),
            "type": "regular",
            "allows_multiple_answers": params.get("allows_multiple_answers", False),
            "allows_revoting": True,
            "members_only": False,
        }
        return self.message_json(self._store(params, params["question"], poll))

    def _api_sendDocument(self, params: dict[str, Any]) -> dict[str, Any]:
        # The text of a document message is its caption; the file id is in `document`.
        m = self._store(params, params.get("caption", ""))
        m.document = params["document"]
        return self.message_json(m)

    def _get(self, params: dict[str, Any]) -> Sent:
        key = (int(params["chat_id"]), int(params["message_id"]))
        if key not in self.messages:
            raise _ApiError("Bad Request: message to edit not found")
        return self.messages[key]

    def _api_editMessageText(self, params: dict[str, Any]) -> dict[str, Any]:
        m = self._get(params)
        markup = params.get("reply_markup")
        if params["text"] == m.text and markup == m.reply_markup:
            raise _ApiError(
                "Bad Request: message is not modified: specified new message content and "
                "reply markup are exactly the same as a current content and reply markup"
            )
        m.history.append(m.text)
        m.text, m.reply_markup = params["text"], markup
        return self.message_json(m)

    def _api_editMessageReplyMarkup(self, params: dict[str, Any]) -> dict[str, Any]:
        m = self._get(params)
        markup = params.get("reply_markup")
        if markup == m.reply_markup:
            raise _ApiError("Bad Request: message is not modified")
        m.reply_markup = markup
        return self.message_json(m)

    def _api_stopPoll(self, params: dict[str, Any]) -> dict[str, Any]:
        m = self._get(params)
        assert m.poll is not None, "stopPoll on a non-poll message"
        if m.poll["is_closed"]:
            raise _ApiError("Bad Request: poll has already been closed")
        m.poll["is_closed"] = True
        m.reply_markup = None
        return m.poll

    def _api_pinChatMessage(self, params: dict[str, Any]) -> bool:
        self.pinned.add((int(params["chat_id"]), self._get(params).message_id))
        return True

    def _api_unpinChatMessage(self, params: dict[str, Any]) -> bool:
        self.pinned.discard((int(params["chat_id"]), int(params["message_id"])))
        return True

    def _api_getFile(self, params: dict[str, Any]) -> dict[str, Any]:
        file_id = str(params["file_id"])
        return {"file_id": file_id, "file_unique_id": file_id, "file_path": file_id}

    def _api_answerCallbackQuery(self, params: dict[str, Any]) -> bool:
        return True

    def _api_setMessageReaction(self, params: dict[str, Any]) -> bool:
        return True

    def _api_setMyCommands(self, params: dict[str, Any]) -> bool:
        return True

    def _api_deleteMessage(self, params: dict[str, Any]) -> bool:
        self.messages.pop((int(params["chat_id"]), int(params["message_id"])), None)
        return True

    def _api_approveChatJoinRequest(self, params: dict[str, Any]) -> bool:
        user_id = int(params["user_id"])
        if user_id not in self.join_requests:
            raise _ApiError("Bad Request: HIDE_REQUESTER_MISSING")
        self.join_requests.remove(user_id)
        self.approved.append(user_id)
        return True

    def _api_getChatAdministrators(self, params: dict[str, Any]) -> list[dict[str, Any]]:
        return [{"status": "creator", "user": u, "is_anonymous": False} for u in self.admins]


class _ApiError(Exception):
    def __init__(self, description: str) -> None:
        self.description = description
