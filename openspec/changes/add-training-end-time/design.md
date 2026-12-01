# Design

## Context

Motivazione in proposal.md. Stato attuale:

- `RecurringTraining` e `TrainingSession` hanno solo `start_time`.
- I tre formati di inserimento sono letti da `schedule/service.py`: `parse_slot` (`mar 20:00 luogo`), `parse_dated_slot` (`GG/MM/AAAA 20:00 luogo`) e `parse_time_place` (`21:00 [luogo]`). Gli handler mettono il risultato in `user_data` (`slot`, `edit`) e poi chiamano `add_recurring`, `update_recurring`, `add_extra` ed `edit_session` dopo il passo della posizione.
- `materialize` copia i campi della ricorrenza nella sessione; `update_recurring` propaga inizio e luogo alle sessioni future non `modified` e senza sondaggio.
- L'orario viene mostrato con `fmt_time(start_time)` in sei punti: `field_attendance/jobs.py` (domanda del sondaggio, messaggio informativo), `field_attendance/handlers.py::_session_label`, `schedule/handlers.py::_label`, la lista delle ricorrenze e `format_lookup`, e `carpool/jobs.py::render` (intestazione).
- Il dato esistente non ha una fine: la colonna nuova deve essere nullable.

## Goals / Non-Goals

**Goals:**
- Un solo parser e un solo formatter per l'intervallo, riusati da tutti i formati e da tutti i messaggi.
- I dati già salvati restano validi senza riscritture.

**Non-Goals:**
- Usare la fine per altre logiche (chiusura passaggi, meteo, statistiche): restano sull'inizio.

## Decisions

### Dati
- `end_time: Mapped[time | None]` su `recurring_trainings` e `training_sessions`. Migrazione Alembic con `op.add_column` nativo (`nullable=True`), senza `batch_alter_table`: su SQLite con `foreign_keys=ON` il batch ricrea `training_sessions`, e il drop della vecchia tabella cancella a cascata `field_attendance` e le tabelle carpool. Il downgrade usa `op.drop_column` nativo (SQLite ≥ 3.35), come nella migrazione carpool.
- Nessun valore di default: la scelta dell'utente è "vecchi senza fine".

### Parsing (`core/timeutil.py`)
- `parse_time_range(text) -> tuple[time, time] | None`: accetta `HH:MM-HH:MM` (anche `H:MM`, trattino senza spazi), riusa `parse_time` per i due lati, restituisce `None` se manca la fine, se un lato non è valido o se `end <= start`.
- `fmt_time_range(start, end) -> str`: `"20:00–22:00"`, oppure `"20:00"` se `end` è `None`.
- Vivono in `core/timeutil.py` perché li usano schedule, field_attendance e carpool.

### Parser di schedule
- `parse_slot` → `(weekday, start, end, location)`, `parse_dated_slot` → `(day, start, end, location)`, `parse_time_place` → `(start, end, location | None)`.
- Il secondo token è sempre l'intervallo. Errore con il formato d'esempio aggiornato (`mar 20:00-22:00 Parco Nord`, `GG/MM/AAAA 20:00-22:00 luogo`, `21:00-23:00 [nuovo luogo]`) e distinzione tra "manca la fine / formato" e "la fine deve essere dopo l'inizio".
- Gli handler restano sullo stesso passo (`SLOT` o `EDIT_TIME`) in caso di errore, come oggi.
- I prompt degli handler mostrano il nuovo formato.

### Service
- `add_recurring`, `update_recurring`, `add_extra`, `edit_session` prendono `end: time | None` come parametro keyword con default `None`. Il default esiste solo per i chiamanti interni e i test esistenti; l'obbligo per gli admin è nei parser. Alternativa scartata: parametro obbligatorio, che costringerebbe a riscrivere ogni test che crea sessioni senza cambiare comportamento.
- `materialize` copia `end_time`; `update_recurring` lo propaga alle sessioni pendenti insieme all'inizio; `edit_session` lo imposta.
- `Planned` (lookup) acquista `end_time`.

### Visualizzazione
- Tutti i sei punti passano da `fmt_time(x.start_time)` a `fmt_time_range(x.start_time, x.end_time)`.
- Il ping delle 13:00 e l'avviso di ritiro passaggio restano "allenamento delle 20:00": nominano l'allenamento, non ne descrivono la durata.

## Risks / Trade-offs

- [Gli admin abituati al vecchio formato] → Messaggio d'errore con l'esempio esatto; nessun dato perso, si riscrive subito.
- [Dati vecchi senza fine per sempre se nessuno li modifica] → Accettato dall'utente. Le sessioni future si rigenerano dalla ricorrenza: basta modificare la ricorrenza una volta perché tutte le sessioni future non toccate a mano prendano la fine.
- [Domanda del sondaggio più lunga] → Resta nel limite di 300 caratteri già applicato (`QUESTION_MAX`).

## Migration Plan

1. `uv run alembic revision --autogenerate -m "add training end time"`, sostituire il batch generato con `op.add_column` / `op.drop_column` nativi, `uv run alembic upgrade head`.
2. Verificare su una copia di `data/bot.db` che upgrade e downgrade lascino invariate le righe di `field_attendance` e delle tabelle carpool.
3. Deploy con `docker compose up -d --build`; in locale ricordarsi `uv run alembic upgrade head` prima di avviare il bot.
4. Gli admin aggiornano le ricorrenze con `/ricorrenti` per aggiungere la fine.
