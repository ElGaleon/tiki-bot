# Proposal

## Why

Il sondaggio del campo si perde tra i messaggi del topic e chi arriva tardi non lo trova. I responsabili materiale ricevono solo la menzione e non sempre sanno cosa devono fare.

## What Changes

- Il bot fissa il sondaggio nel topic campo appena lo pubblica, senza notifica, e lo toglie dai fissati quando lo chiude (alle 15:00, al riavvio o se l'allenamento viene annullato).
- Il messaggio dei responsabili materiale, anche quello del ricalcolo con `/responsabili`, elenca i compiti del responsabile.

## Capabilities

### New Capabilities
- Nessuna.

### Modified Capabilities
- `field-attendance`: il sondaggio aperto resta fissato nel topic campo.
- `equipment-duty`: il messaggio dei responsabili contiene i compiti.

## Impact

- Codice: `features/field_attendance/jobs.py` (pin/unpin), `features/equipment/service.py` (testo); test con Telegram simulato.
- Nessuna migrazione: il messaggio da togliere è già salvato in `poll_message_id`.
- Setup manuale: il bot admin deve avere il permesso "Fissa messaggi". Senza permesso il sondaggio funziona lo stesso, non fissato, e il bot scrive un warning nel log.
