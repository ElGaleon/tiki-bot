# Design

## Context

- Il sondaggio si chiude in `field_attendance/jobs.py::close_poll`, chiamato dal job delle 15:00 e dal catch-up all'avvio; `poll_closed` rende la chiusura idempotente.
- `stats/service.py::compute` conta già le presenze al campo per giocatore in un intervallo (sessioni tenute, non annullate).
- I file Telegram si possono rinviare con il loro `file_id` senza scaricarli.

## Decisions

### Scheda palestra
- Tabella `gym_plans` (id, `file_id`, `file_name`, `uploaded_at`, `uploaded_by`). `/scheda` invia la riga più recente: le vecchie restano come storico senza codice in più.
- Il file non viene scaricato: si salva solo il `file_id`, quindi niente disco né limiti di dimensione lato bot.
- Formato accettato se il nome finisce in `.pdf`/`.xlsx` oppure il MIME è PDF/XLSX. Controllo in `service.is_allowed`.
- Caricamento con una `ConversationHandler` come `/paste_aggiungi` (`/annulla` come fallback); l'admin viene ricontrollato al momento del file.

### Responsabili materiale
- Tabella `equipment_duties` (PK `session_id`, `player_id`). Il numero di turni di un giocatore è il numero di righe: tutto lo storico, non solo la stagione.
- Scelta in una funzione pura `pick(presences, duties, n, rng)` per testarla senza DB, con `rng: random.Random` iniettato.
- Pool: presenti ordinati per presenze negli ultimi 28 giorni (`compute(day-27, day, day)`); entra chi ha presenze ≤ quelle del quarto. Conteggio assoluto, come la classifica. L'allenamento appena chiuso conta +1 per tutti i presenti, quindi non cambia l'ordine.
- Le "settimane saltate" non richiedono logica: senza allenamenti nel periodo nessuno accumula presenze lì.
- La scelta avviene nella stessa transazione che imposta `poll_closed`: un riavvio non sceglie due volte. Se l'invio del messaggio fallisce, la scelta resta salvata e il messaggio è perso (log).
- Allenamento annullato o senza presenti: nessuna scelta, nessun messaggio.
- Correzioni admin dopo le 15:00 non cambiano i responsabili già scelti.
- `EQUIPMENT_DUTY_COUNT = 4`, `EQUIPMENT_WINDOW_DAYS = 28` in `config.py` (regole di squadra, non variabili d'ambiente).

## Risks / Trade-offs

- [Giocatore nuovo con poche presenze esce spesso] → Accettato: la rotazione per turni già fatti lo compensa nel tempo.
- [`file_id` legato al bot] → Se si cambia token del bot, la scheda va ricaricata.

## Migration Plan

1. `uv run alembic upgrade head` (solo `create_table`, nessuna tabella esistente toccata).
2. Deploy con `docker compose up -d --build`.
3. Un admin carica la prima scheda con `/scheda_aggiungi`.
