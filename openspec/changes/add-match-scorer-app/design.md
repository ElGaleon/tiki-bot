# Design

## Context

- Motivazione: `proposal.md`. Requisiti: `specs/match-scoring/spec.md`. Modello, codici e regole di punteggio: change `add-match-stats` (da implementare prima).
- Il bot gira in polling dentro un solo processo asyncio (`python-telegram-bot`), con `post_init`/`post_shutdown` in `app.py` e `AdminCache` (TTL 5 min) in `core/auth.py`.
- Il container `web` (Streamlit) legge lo stesso SQLite in sola lettura; il reverse proxy HTTPS esiste già.
- `starlette` 1.x e `uvicorn` 0.55 sono già nell'ambiente tramite `streamlit`.

## Goals / Non-Goals

**Goals:**
- Un solo processo che scrive su SQLite.
- Mini App senza build step: un file HTML con JS e CSS inline.

**Non-Goals:**
- Framework frontend, bundler, PWA installabile o service worker.
- Accesso dal browser fuori da Telegram.

## Decisions

### Server HTTP nel processo del bot
- Starlette + uvicorn avviati in `_post_init` come task sullo stesso event loop, fermati in `_post_shutdown` (`server.should_exit = True`, poi `await` del task).
- `uvicorn.Server.serve()` cattura SIGINT/SIGTERM con `capture_signals()` e li toglierebbe a `run_polling`: si usa una sottoclasse che sostituisce `capture_signals` con un `contextlib.nullcontext()`. Un test verifica che l'arresto del bot fermi anche il server.
- Ascolta su `0.0.0.0:SCORER_PORT` (costante in `config.py`, 8091) dentro il container; `docker-compose.yml` la pubblica solo su `127.0.0.1:8091`.
- Alternative scartate: server nel container `web` (due processi che scrivono su SQLite, `database is locked`); `aiohttp` (dipendenza nuova, mentre starlette/uvicorn ci sono già); `sendData` della Mini App (limite di 4096 byte e niente salvataggio incrementale).

### Autenticazione
- Header `Authorization: tma <initData>` su ogni chiamata `/api/`.
- Verifica come da documentazione Telegram: `secret = HMAC_SHA256(key="WebAppData", msg=bot_token)`, `hash` atteso = `HMAC_SHA256(secret, data_check_string)` con i campi ordinati tranne `hash`; confronto con `hmac.compare_digest`; `auth_date` entro 24 ore (copre una sessione lunga di video).
- Poi `AdminCache.is_admin(user.id)` a ogni richiesta, come per le callback admin. 401 per firma non valida o scaduta, 403 per non admin.
- Funzione pura `scoring/auth.py::verify_init_data(init_data, bot_token, now) -> int (user_id)`, testata con dati firmati nel test.

### API
```
GET    /app/                               Mini App (file statico)
GET    /api/players                        registrati non staff: id, nome
GET    /api/matches?since=<data>           partite recenti con punteggio
POST   /api/matches                        crea; body con client_id (uuid) -> idempotente
GET    /api/matches/{id}                   partita con presenti e tutti i punti
GET    /api/attendance?date=<data>         presenti all'allenamento del campo quel giorno
PUT    /api/matches/{id}/players           sostituisce presenti e squadre {players, teams} (idempotente)
PATCH  /api/matches/{id}                   data, tipo, torneo, avversario, finished
PUT    /api/matches/{id}/points/{n}        sostituisce il punto n (idempotente)
DELETE /api/matches/{id}/points/{n}        elimina e rinumera
POST   /api/matches/{id}/points/{n}/insert inserisce un punto vuoto in n, sposta i successivi
```
- Corpo del punto: `{line, players: [id], events: [[player_id, code]], puller_id, hang_time}`. Validazione al confine: codici in `EVENT_WEIGHTS`, giocatori esistenti e non staff, `n >= 1` e al massimo un punto oltre l'ultimo (niente buchi), `hang_time` tra 0 e 20 s.
- `matches.client_id` (uuid generato dalla Mini App, unique, nullable) rende idempotente la creazione: un nuovo invio dopo una risposta persa restituisce la stessa partita. Richiede una migrazione.
- La logica (sostituzione, rinumerazione, inserimento) va in `features/matches/service.py`, così handler HTTP e import condividono le regole; `scoring/api.py` fa solo parsing, auth e risposta JSON.
- Il server applica i punti nell'ordine in cui arrivano; sostituire un punto intero rende sicuro il reinvio.

### Mini App
- `features/scoring/static/index.html`: JS vanilla, `telegram-web-app.js` dal CDN di Telegram, tema dai colori di Telegram.
- Schermate: elenco partite + "Nuova"; inserimento punto (griglia di pulsanti dei giocatori: tap = in linea; per i giocatori in linea, riga di codici; puller e tempo in fondo; "Salva punto" e frecce punto precedente/successivo); impostazioni partita (data, tipo, fine partita).
- Stato locale in `localStorage`: partite create e coda di operazioni in attesa (`create`, `put point`, `delete`, `patch`). Un loop invia la coda in ordine quando `navigator.onLine` o dopo un errore di rete, con backoff; un errore 4xx toglie l'operazione dalla coda e la mostra come errore, un errore di rete la lascia.
- Una partita creata offline vive con il `client_id` finché il server non restituisce l'`id`; le operazioni in coda la riferiscono per `client_id` e vengono riscritte all'arrivo dell'`id`.

### /partita
- `features/scoring/handlers.py`: comando solo privato, `require_admin`, risposta con `InlineKeyboardButton(web_app=WebAppInfo(url=f"{WEBAPP_BASE_URL}/app/"))`. `WEBAPP_BASE_URL` in `.env` (dipende dal deploy); senza valore il server non parte e `/partita` risponde che l'app non è configurata.

## Risks / Trade-offs

- [La Mini App si apre solo con rete] → al campo va aperta prima della partita; poi lavora offline. Scritto nel README.
- [`localStorage` cancellato da Telegram o dal telefono con punti in attesa] → contatore dei punti in attesa sempre visibile; il server ha tutto ciò che ha già ricevuto.
- [Due admin sulla stessa partita] → vince l'ultimo invio per punto; fuori scope un blocco, segnalato nel README.
- [`auth_date` di 24 ore] → una Mini App aperta da più di 24 ore va riaperta da `/partita`; la Mini App mostra il messaggio su 401.
- [Sottoclasse di `uvicorn.Server`] → dipende da un metodo interno; la versione di uvicorn resta vincolata in `pyproject.toml` e il test di arresto la copre.

## Migration Plan

1. Implementare dopo `add-match-stats`. Migrazione Alembic per `matches.client_id`.
2. Deploy: `WEBAPP_BASE_URL` in `.env`, porta in `docker-compose.yml`, regole `/app/` e `/api/` nel reverse proxy (esempio nel README).
3. Prova nel gruppo Telegram di test, poi uso al primo allenamento; il foglio resta disponibile come riserva per qualche settimana.
4. Rollback: togliere la porta e la regola del proxy; i dati salvati restano validi per `match-stats`.

## Presenti

- `match_players` (di `add-match-stats`) sono i presenti. Nella creazione di un allenamento la Mini App chiama `/api/attendance` e preseleziona i presenti al campo del giorno (`FieldAttendance.present` delle sessioni tenute in quella data); l'admin li modifica nella schermata della partita. Gli altri tipi partono vuoti.
- Allenamento chiari contro scuri: `match_players.team` (`light`/`dark`, nullable). La partita espone `teams` {id: squadra}; il punteggio di un allenamento è calcolato per squadra dal marcatore di ogni punto (`team_score`). Nella schermata del punto un filtro Tutti/Chiari/Scuri riduce l'elenco.
