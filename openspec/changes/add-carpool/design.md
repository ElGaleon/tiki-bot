# Design

## Context

Motivazione in proposal.md. Stato attuale rilevante del codice:

- `features/topics/service.py` definisce i ruoli in `ROLES = (CAMPO, PALESTRA, GENERALE)`. `/imposta_topic` valida contro questa tupla.
- `features/field_attendance/jobs.py` pubblica i sondaggi alle 07:00 (`open_todays_polls`) e ha un `catch_up` all'avvio.
- `features/field_attendance/service.py` cambia la presenza in due punti: `record_poll_answer` (voto) e `toggle_admin` (correzione admin). Entrambi chiamati da `field_attendance/handlers.py`.
- `features/schedule/handlers.py::cancel_confirmed` annulla la sessione e già chiama un'altra feature (`field_jobs.close_poll`) dopo il commit. Questo è il precedente per le chiamate tra feature.
- `/start` in privata è gestito da `features/roster/handlers.py`, con payload deep link `registrami`.
- Il bot non può scrivere in privata a chi non ha mai avviato la chat con lui.

## Goals / Non-Goals

**Goals:**
- Il DB è l'unica fonte di verità per offerte e passeggeri. Il messaggio Telegram si ricostruisce sempre dal DB.
- I vincoli "un'offerta per guidatore" e "un'auto per passeggero" valgono a livello di DB, non solo nel codice.
- Tutto recuperabile dopo un riavvio, senza stato in `bot_data`.

**Non-Goals:**
- Notifiche private ai guidatori a ogni nuovo passeggero.
- Statistiche sui passaggi.

## Decisions

### Modello dati (una migrazione Alembic)
| Tabella | Campi |
|---|---|
| `carpool_offers` | `id`, `session_id` FK `training_sessions` (CASCADE), `driver_id` FK `players` (CASCADE), `seats` (int 1-8), `departure_place` (String(100), not null), `departure_time` (Time, not null), `created_at`. Unique(`session_id`, `driver_id`) |
| `carpool_rides` | PK(`session_id`, `passenger_id`), `offer_id` FK `carpool_offers` (CASCADE), `created_at` |
| `training_sessions` | nuova colonna `carpool_message_id` (nullable) |

- `session_id` duplicato in `carpool_rides` serve a far valere "un passeggero, un'auto per sessione" con la PK. Alternativa scartata: PK(`offer_id`, `passenger_id`) più controllo applicativo, che lascia aperte le doppie prenotazioni.
- I posti liberi si calcolano (`seats - count(rides)`), non si salvano.
- Ritiro offerta = `DELETE` dell'offerta; i passaggi spariscono per CASCADE (`db/base.py` attiva già `PRAGMA foreign_keys=ON`).

### Modulo `features/carpool/`
- `service.py` (solo `AsyncSession`, niente `telegram`):
  - `parse_departure_time(text, start) -> time`: accetta `HH:MM` (anche `H:MM`), rifiuta formato non valido o orario non precedente a `start`. Funzione pura, testabile senza DB.
  - `upsert_offer(db, session_id, driver_id, seats, place, departure)`: rifiuta `seats` fuori 1-8 o minori dei passeggeri a bordo, `place` vuoto o oltre 100 caratteri dopo lo strip; toglie il guidatore da un'eventuale auto altrui.
  - `toggle_ride(db, offer_id, passenger_id) -> RideResult` (`joined`, `left`, `full`, `other_car`, `own_car`).
  - `withdraw(db, session_id, driver_id) -> list[Player] | None`: restituisce i passeggeri da avvisare, `None` se non c'era offerta.
  - `release_absent(db, session_id, player_id) -> list[Player] | None`: scende se passeggero, ritira se guidatore.
  - `clear_session(db, session_id)`: per l'annullamento.
  - `board(db, session_id) -> Board`: dati per costruire il messaggio, auto ordinate per `departure_time`, poi `created_at`.
  - `is_open(training, now) -> bool`: `now < data + start_time`, sessione `scheduled`.
- `handlers.py`:
  - `render(board, open) -> (text, keyboard | None)`: testo HTML con nomi escaped (`html.escape`, nessuna menzione nel messaggio fisso per non pingare a ogni modifica); menzioni con `core/mention.py` solo nell'avviso di ritiro.
  - `refresh(ctx, bot, session_id)`: legge il DB ed edita il messaggio; ignora `BadRequest: message is not modified`. È la funzione che chiamano le altre feature.
  - Callback e conversazione privata (sotto).
- `jobs.py`: `publish(ctx, bot, session_id)`, job delle 07:00, chiusura all'orario di inizio, catch-up.
- `register(app)` aggiunge handler e job.

### Pulsanti e callback
- "🚗 Offro passaggio" è un pulsante URL `https://t.me/<bot>?start=cp_<session_id>`, non una callback: il deep link apre la chat privata anche a chi non l'ha mai avviata. Alternativa scartata: callback più messaggio privato, che fallisce per chi non ha avviato il bot.
- "🙋 <nome guidatore> (N liberi)", uno per auto: `cp:j:<offer_id>`.
- "❌ Ritiro offerta": `cp:w:<session_id>`. Il guidatore è chi preme, quindi l'id dell'offerta non serve.
- Tutti sotto 64 byte. Ogni callback verifica `is_open` e giocatore registrato, risponde con `query.answer(text, show_alert=True)` in caso di errore, poi `refresh`.

### Conversazione privata dell'offerta
- `CommandHandler("start", ..., filters=private & filters.Regex(r"^/start cp_\d+$"))` registrato in un gruppo di handler con priorità più alta di quello di roster, così il `/start` generico resta a roster.
- Passi: tastiera 1-8 posti (`cpo:<session_id>:<n>`), poi punto di partenza (testo), poi orario di partenza (testo `HH:MM`). Un valore non valido ripete lo stesso passo con il motivo; nessun passo si può saltare.
- Alla fine `upsert_offer` e `refresh` del messaggio nel gruppo.
- Se un admin anticipa l'allenamento (`edit_session`) a prima di un orario di partenza già salvato, l'offerta resta com'è: è un caso raro e il guidatore può rifarla.

### Integrazioni con le altre feature
Stesso schema di `cancel_confirmed` → `close_poll`: la feature che cambia lo stato chiama `carpool` dopo il proprio commit.
- `topics/service.py`: aggiunta `PASSAGGI = "passaggi"` a `ROLES`.
- `field_attendance/handlers.py`: dopo `record_poll_answer` con voto Assente e dopo `toggle_admin` che restituisce `False`, chiama `carpool.release_absent`; se ha restituito passeggeri invia l'avviso; poi `refresh`. Il voto ritirato non chiama nulla.
- `schedule/handlers.py::cancel_confirmed`: chiama `carpool.clear_session` e `refresh` (messaggio "annullato", senza tastiera).
- Allenamento extra di oggi: dove oggi parte subito il sondaggio, parte anche `carpool.publish`.
- Spostamento di orario (`edit_session`): `refresh` e ri-programmazione della chiusura.

### Orari
- 07:00: costante esistente dell'apertura sondaggio, riusata.
- Chiusura: `run_once` all'orario di inizio di ogni sessione pubblicata, con nome `carpool-close-<session_id>` per poterlo rimpiazzare. Il catch-up all'avvio ripubblica i messaggi mancanti di oggi se l'allenamento non è iniziato e ri-programma le chiusure; per le sessioni già iniziate fa un `refresh` chiuso (idempotente). Il controllo `is_open` nelle callback resta la regola vera anche se il job salta.

## Risks / Trade-offs

- [Concorrenza sull'ultimo posto] → Controllo posti e insert nella stessa transazione; PTB gestisce gli update in sequenza di default e SQLite serializza le scritture. Se un giorno si attiva `concurrent_updates`, la PK di `carpool_rides` impedisce comunque doppie auto ma non il superamento dei posti: servirebbe un lock per offerta.
- [Rate limit di `editMessageText`] → Una modifica per azione, volumi da squadra (decine al giorno). Nessuna coda.
- [Voto Assente per errore toglie il passeggero] → Comportamento voluto dallo spec; il giocatore può risalire se c'è posto.
- [Admin anonimi o utenti senza username] → Il messaggio usa il nome registrato, non lo username.
- [Topic passaggi non configurato] → Pubblicazione saltata con warning, come per gli altri topic.

## Migration Plan

1. Prerequisito: `add-team-bot` implementata.
2. `uv run alembic revision --autogenerate -m "add carpool"`, controllo a mano della migrazione, `uv run alembic upgrade head`.
3. Deploy con `docker compose up -d --build` (l'entrypoint applica la migrazione).
4. Nel gruppo: `/imposta_topic passaggi` nel topic "Passaggi".
5. Rollback: copia di `data/bot.db` prima del deploy, `alembic downgrade -1` o ripristino del file, poi tag precedente.
