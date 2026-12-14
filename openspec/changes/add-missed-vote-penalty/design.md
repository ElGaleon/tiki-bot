# Design

## Context

- `field_attendance/jobs.py::close_poll` chiude il sondaggio in una transazione protetta da `poll_closed`: è il punto giusto per gli strike, così un riavvio non conta due volte.
- `service.non_voters` restituisce già i giocatori registrati non staff senza riga in `field_attendance` (né voto né correzione admin).
- `equipment.reassign` cancella tutte le righe di `equipment_duties` del turno e ripesca; `toggle_admin` crea la riga presenza senza guardare lo stato del sondaggio.

## Decisions

### Strike
- Colonna `players.missed_votes` (int, default 0, server_default `0`), nessuna tabella di storico: lo stato serve solo per il prossimo strike.
- Nuova `service.apply_missed_votes(db, training) -> list[tuple[Player, int, bool]]` (giocatore, contatore dopo, entrato in lista paste), chiamata in `close_poll` dentro la stessa transazione, solo se `status == SESSION_SCHEDULED`. Costante `MISSED_VOTES_LIMIT = 3` in `config.py`.
- Al limite: `pastry.add(db, player.id, "sondaggio", today, None)` e contatore a 0. Costante `MISSED_VOTE_REASON = "sondaggio"` in `pastry/service.py`, come `BIRTHDAY_REASON`.
- Messaggio unico dopo la transazione, nel topic campo in risposta al sondaggio. Errori Telegram solo loggati: gli strike restano salvati anche se il messaggio fallisce, come per i responsabili.
- Il catch-up all'avvio chiude i sondaggi arretrati con la stessa funzione: nessun codice a parte.

### Extra responsabili
- Colonna `equipment_duties.extra` (bool, default false).
- `toggle_admin` resta senza Telegram. Il handler `toggle` legge prima se la riga esisteva: se il sondaggio è chiuso, la riga non c'era, il giocatore non è staff e passa a presente, chiama `equipment.add_extra(db, training, player)` (idempotente per la PK) e poi annuncia nel topic campo con `duty_text`-like breve.
- Togliere la presenza non tocca `equipment_duties`: l'extra resta.
- `reassign` cancella solo le righe con `extra = false`, e `assign` esclude dal pool i giocatori che sono già extra, così il ricalcolo dà 4 + extra senza duplicare.
- `assign` conta i turni con tutte le righe (extra incluse): lo storico premia chi ha già fatto il turno.

### Strike già dato
- L'aggiunta dell'admin dopo la chiusura non tocca `missed_votes`: lo strike punisce la mancata risposta in tempo, l'extra la mancata presenza dichiarata.

## Risks / Trade-offs

- [Un admin sbaglia giocatore] → L'extra non si toglie con la tastiera presenze. Accettato: per ora si ricalcola a mano sul DB; un comando di rimozione è fuori scope.
- [Utenti registrati dopo il sondaggio sono contati come non votanti] → Accettato: `registered` vale al momento della chiusura.
- [Il messaggio dei non votanti espone chi non vota] → È lo scopo della regola.

## Migration Plan

1. `uv run alembic revision --autogenerate -m "missed votes and extra duty"`, verificare i due `add_column` con default.
2. `uv run alembic upgrade head` e deploy con `docker compose up -d --build`.
3. Tutti i contatori partono da 0.
