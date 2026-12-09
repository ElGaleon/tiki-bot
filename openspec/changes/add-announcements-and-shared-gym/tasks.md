# Tasks

## 1. Username dei giocatori

- [x] 1.1 Migrazione Alembic `players.username` (String(32), nullable, unique) e campo su `Player`; verifica `uv run alembic upgrade head` e `downgrade -1` su un DB di prova
- [x] 1.2 `roster/service.py`: `get_or_create` e `register` accettano `username` e lo aggiornano in minuscolo (azzerandolo su un altro giocatore che lo aveva); `by_username`. Aggiornare tutti i chiamanti. Test unitari in-memory per aggiornamento, collisione e lookup case-insensitive

## 2. Palestra condivisa

- [x] 2.1 `gym/handlers.py::on_photo`: estrarre `MENTION`/`TEXT_MENTION` dalla didascalia, risolvere i giocatori, escludere bot e autore, `checkin` per ciascuno nella stessa transazione, 🔥 se almeno una presenza nuova, risposta con presenze aggiunte e tag non riconosciuti
- [x] 2.2 Test scenario in `tests/scenarios/` con il Telegram simulato: due taggati, taggato già presente, autore già presente, tag sconosciuto, `text_mention`, foto inoltrata e altro topic senza presenze

## 3. Annunci

- [x] 3.1 `config.py`: `owner_user_id: int | None = None`; `.env.example` documenta `OWNER_USER_ID`
- [x] 3.2 `features/announcements/handlers.py` + `register`: `ConversationHandler` privato `/annuncio` → testo → anteprima `an:ok`/`an:no` → pubblicazione HTML nel topic generale; ricontrollo creatore nel callback; `/annulla` e timeout; registrare la feature in `app.py` (fuori dai menu comandi)
- [x] 3.3 Test scenario: creatore pubblica (messaggio nel thread generale con formattazione), annulla, non creatore e admin rifiutati, comando nel gruppo ignorato, creatore non configurato, topic generale mancante

## 4. Docs e verifica

- [x] 4.1 README: `/annuncio`, `OWNER_USER_ID`, tag nella foto palestra
- [x] 4.2 `uv run pytest`, `uv run mypy src`, `uv run ruff check` puliti
