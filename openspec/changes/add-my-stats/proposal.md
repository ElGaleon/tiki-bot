# Proposal

## Why

Un giocatore vuole sapere a quanti allenamenti al campo e in palestra è andato e con che percentuale, senza cercarsi in `/classifica` (solo il mese) o calcolare le date per `/stats`. Il sito dà lo storico, ma serve aprire un link.

## What Changes

- Nuovo comando `/mie_stats`: il giocatore che lo invia vede solo le proprie statistiche sulla stagione in corso fino a oggi: presenze al campo su allenamenti tenuti, con percentuale, e check-in in palestra, con percentuale dell'obiettivo settimanale.
- Funziona in privato e nel gruppo.
- Utente non registrato: gli si chiede di registrarsi. Staff: risponde che lo staff non è nelle statistiche.
- Il comando entra nei menu comandi di privato e gruppo.

## Capabilities

### New Capabilities
- Nessuna.

### Modified Capabilities
- `attendance-stats`: aggiunge le statistiche personali `/mie_stats`.

## Impact

- Codice: `features/stats/service.py` (riepilogo di un giocatore e testo), `features/stats/handlers.py` (`/mie_stats`), `features/schedule/service.py` (periodo della stagione fino a oggi, spostato da `dashboard/data.py` per usarlo anche nel bot), `app.py` (menu comandi).
- Nessuna migrazione, nessuna dipendenza nuova.
