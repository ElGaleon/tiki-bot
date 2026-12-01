# Design

## Context

Motivazione in proposal.md. Stato attuale rilevante:

- `features/schedule/service.py::materialize(session, today)` crea le sessioni dei prossimi 14 giorni (`SCHEDULE_HORIZON_DAYS`) dalle ricorrenze attive. La chiamano il job delle 00:05, il catch-up all'avvio, il sondaggio delle 07:00 e `add_recurring` / `update_recurring`.
- `_pending_from(rec_id, today)` identifica le sessioni future di una ricorrenza senza sondaggio; `deactivate_recurring` le cancella. Stesso criterio da riusare per la pulizia fuori stagione.
- Il passo posizione è `schedule/handlers.py::place_given`, condiviso da `/ricorrenti`, `/allenamento_extra` e `/modifica_allenamento`. Oggi accetta posizione Telegram, `lat,lon` (`service.parse_coords`) o `-`.
- `AppContext.http` è un `httpx.AsyncClient` già usato per Open-Meteo.
- `chat_guard` limita già il bot al gruppo configurato e alle chat private.

## Goals / Non-Goals

**Goals:**
- `/allenamento` risponde giusto anche oltre l'orizzonte dei 14 giorni, senza scrivere nel DB.
- La stagione si applica in un solo punto: la materializzazione e la proiezione delle ricorrenze.

**Non-Goals:**
- Storico delle stagioni.
- Validare che il link punti davvero a un campo sportivo.

## Decisions

### Stagione
- Tabella `seasons`: `id` (PK, sempre 1), `start_date`, `end_date`. Una riga al massimo. Alternativa scartata: colonne su `recurring_trainings`, che obbligano a ripetere le date per ogni ricorrenza (scelta dell'utente: un solo comando).
- `service.get_season(db) -> Season | None` e `in_season(season, day) -> bool` (`True` senza stagione).
- `service.set_season(db, start, end, today)`: valida `end >= start`, fa `merge` della riga 1, cancella le sessioni con `recurring_id` non nullo, `date >= today`, `poll_id IS NULL` e data fuori stagione, poi chiama `materialize`. Le sessioni con sondaggio restano (scenario "sondaggio già inviato"). Le sessioni passate non si toccano: le statistiche restano intatte.
- `materialize` salta i giorni con `not in_season(...)`. Tutti i chiamanti esistenti ereditano il limite senza modifiche.
- Gli extra non passano da `materialize`, quindi restano liberi.
- Handler `/stagione` in privata, admin: senza argomenti mostra la stagione; con due date `GG/MM/AAAA` (`timeutil.parse_date`) la imposta. Comando singolo, niente `ConversationHandler`.

### `/allenamento`
- In `schedule/service.py`: `parse_lookup_day(arg, today) -> date | None` (`oggi`, `domani`, `%d/%m/%y`, `%d/%m/%Y` via `strptime`, che rifiuta il 31/02).
- `trainings_on(db, day, today) -> list[Planned]`, dove `Planned` porta orario, luogo, coordinate e stato:
  - sessioni già nel DB per quel giorno, anche annullate;
  - se `day >= today` e `in_season(day)`: per ogni ricorrenza attiva di quel giorno della settimana senza sessione `(recurring_id, day)` nel DB, una voce "prevista" calcolata dalla ricorrenza. È la stessa regola di `materialize`, senza scrittura: copre le date oltre i 14 giorni. Una sessione annullata o modificata nel DB vince sulla ricorrenza.
  - ordinate per orario.
- Handler `CommandHandler("allenamento")` senza filtro di chat (ci pensa `chat_guard`). Messaggio HTML con luogo escaped e link `https://www.google.com/maps/search/?api=1&query=<lat>,<lon>` quando ci sono le coordinate.
- Aggiunta di `BotCommand("allenamento", ...)` in `app.COMMANDS`.

### Link Google Maps
- In `schedule/service.py`, funzione pura `coords_from_maps_url(url) -> tuple[float, float] | None`. Sull'URL decodificato (`urllib.parse.unquote`) prova, in quest'ordine:
  1. `!3d<lat>!4d<lon>`: il segnaposto del luogo, più preciso della vista;
  2. parametri `q`, `query`, `ll`, `center`, `destination` con `lat,lon`;
  3. `@<lat>,<lon>`: il centro della mappa;
  4. `/<lat>,<lon>` nel path.
  Valida i range come `parse_coords`.
- `async resolve_maps_link(http, text) -> tuple[float, float]`:
  - accetta solo `https` con host `google.<tld>`, `www.google.<tld>`, `maps.google.<tld>`, `maps.app.goo.gl` o `goo.gl` (path `/maps`); altrimenti `ScheduleError`;
  - per `maps.app.goo.gl` / `goo.gl` fa `http.stream("GET", url, follow_redirects=True, timeout=5)` sul client condiviso e usa l'URL finale senza leggere il corpo; il limite di redirect è quello predefinito di httpx (20), perché `max_redirects` si imposta solo sul client;
  - errori di rete, timeout o nessuna coordinata → `ScheduleError` con messaggio in italiano.
- Il decode dell'URL intero copre il caso UE in cui Google reindirizza a `consent.google.com/...?continue=<url maps codificato>`.
- `place_given`: se il testo inizia con `http`, usa `resolve_maps_link`; altrimenti il percorso attuale. Errore → stesso passo `PLACE`. Aggiornato `PLACE_PROMPT` con la nuova opzione.

## Risks / Trade-offs

- [Google cambia il formato degli URL] → Quattro pattern indipendenti; se nessuno funziona l'admin ha ancora posizione Telegram e `lat,lon`.
- [Link corto che porta a una ricerca senza coordinate] → Errore chiaro e nuova richiesta.
- [Richieste HTTP da input dell'utente] → Solo admin, solo host Google in ingresso, nessun corpo letto, timeout 5 s.
- [Accorciare la stagione cancella allenamenti modificati a mano] → Accettato: fuori stagione non devono esserci ricorrenti; quelli con sondaggio restano.
- [`%d/%m/%y` interpreta `69`-`99` come 1969-1999] → Irrilevante per un calendario di allenamenti; la data passata dà "Nessun allenamento".

## Migration Plan

1. `uv run alembic revision --autogenerate -m "add seasons"`, controllo a mano (solo `create_table`, nessun batch su tabelle esistenti), `uv run alembic upgrade head`.
2. Deploy con `docker compose up -d --build`.
3. Un admin imposta `/stagione` in privata. Senza questo passo nulla cambia.
4. Rollback: `alembic downgrade -1` rimuove solo `seasons`.
