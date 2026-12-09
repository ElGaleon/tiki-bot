# Design

## Context

- Admin = admin del gruppo (`AdminCache`), ma `/annuncio` è per una sola persona, il creatore del bot, non per tutti gli admin. Oggi nessuna impostazione identifica il creatore.
- Il check-in palestra (`features/gym/handlers.py::on_photo`) registra solo l'autore della foto via `roster.get_or_create` e `service.checkin`, che già impone una presenza al giorno.
- `Player` non salva lo username Telegram. La Bot API non risolve `@username` di un utente in user id: l'unico modo per riconoscere un tag `@username` è conoscere lo username in anticipo. I tag a utenti senza username arrivano come entità `text_mention` che contiene già l'utente.
- Le conversazioni multi-step usano `ConversationHandler` (es. `pastry`, `gym_plan`) con `CONVERSATION_TIMEOUT_SECONDS`.

## Goals / Non-Goals

**Goals:**
- `/annuncio` privato, con anteprima e conferma, pubblicato nel topic generale.
- Presenza palestra ai giocatori taggati nella didascalia della foto, riusando le regole del check-in.

**Non-Goals:**
- Annunci con foto/allegati, fissati, programmati o in altri topic.
- `/annuncio` nei menu comandi (resta nascosto: è per una persona sola).
- Tag aggiunti modificando la didascalia dopo l'invio.
- Rimozione della presenza dei taggati se la foto viene cancellata (resta `/palestra_correggi`).

## Decisions

- **Creatore = `OWNER_USER_ID` in `.env`** (`Settings.owner_user_id: int | None = None`). Alternativa: proprietario del gruppo (`ChatMemberOwner` da `getChatAdministrators`). Scartata: il creatore del bot non è per forza il proprietario del gruppo e il controllo esplicito è più chiaro. Non configurato = comando riservato per tutti (fail closed). È un id di deploy come `GROUP_CHAT_ID`, non un orario, quindi va in env.
- **Nuova feature `features/announcements/`** con solo `handlers.py` e `register`: non c'è logica di dominio né DB, quindi niente `service.py`. Il controllo creatore è un helper locale (`is_owner`), non in `core/auth.py`, finché c'è un solo uso.
- **Conversazione**: `/annuncio` (privato) → stato TESTO → il creatore invia un messaggio di testo → il bot salva `message.text_html` in `user_data` e risponde con l'anteprima e i pulsanti `an:ok` / `an:no` → callback ricontrolla il creatore, pubblica con `ParseMode.HTML` nel thread del topic `generale` e chiude. `text_html` è HTML generato da Telegram dalle entità, quindi è già escapato e mantiene la formattazione. `/annulla` e timeout chiudono senza pubblicare. Lo stato vive in `user_data`: dopo un riavvio la conversazione è persa e basta ripetere `/annuncio` (accettabile, nessun dato di dominio).
- **Username su `Player`**: colonna `username` nullable (senza `@`, confronto case-insensitive salvandolo in minuscolo), aggiornata in `roster.get_or_create` e `roster.register` quando differisce da quella salvata. Questi punti vedono già ogni voto ai sondaggi, ogni foto palestra e la registrazione, quindi i giocatori attivi vengono aggiornati entro un ciclo di allenamenti. Alternativa: handler su ogni messaggio del gruppo che aggiorna lo username. Scartata per ora: una query per ogni messaggio per un guadagno piccolo.
- **Parsing tag**: in `on_photo`, `message.parse_caption_entities([MENTION, TEXT_MENTION])`. `TEXT_MENTION` → `get_or_create` dall'utente dell'entità (saltando i bot). `MENTION` → nuova `roster.by_username`; non trovato → elenco dei non riconosciuti. Si deduplica per player id e si esclude l'autore. Ogni taggato passa per `service.checkin` con la data e il message id della foto, nella stessa transazione dell'autore. La logica di estrazione degli username/utenti dalla didascalia resta nell'handler (è parsing di Telegram); `service.py` resta senza `telegram`.
- **Feedback**: reazione 🔥 se almeno una presenza (autore o taggati) è nuova. Risposta testuale solo se ci sono taggati: chi ha avuto la presenza (con `mention_player`) e i tag non riconosciuti (escapati). Nessuna risposta se tutti i taggati erano già presenti e non ci sono tag sconosciuti.

## Risks / Trade-offs

- [Username non ancora noto dopo il deploy] → il bot risponde che non riconosce il tag e suggerisce di scrivere al bot o votare un sondaggio; un admin può correggere con `/palestra_correggi`.
- [Username cambiato o riassegnato a un altro utente] → aggiornato al primo contatto; collisione fra due giocatori: si aggiorna quello che scrive e si azzera lo stesso username sull'altro, così il vincolo resta univoco.
- [Abuso: taggare chi non c'era] → squadra di fiducia; correzione admin esistente.
- [Id creatore sbagliato in `.env`] → comando inutilizzabile ma sicuro (fail closed).

## Migration Plan

- Migrazione Alembic: `players.username` `String(32)` nullable con indice univoco (SQLite ammette più NULL). Downgrade: drop colonna. Nessun backfill.
- Aggiungere `OWNER_USER_ID` a `.env` sul VPS, poi `docker compose up -d --build`.
