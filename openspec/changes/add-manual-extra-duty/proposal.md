# Proposal

## Why

Gli extra si aggiungono solo correggendo la presenza di chi non ha votato. Il coach vuole poter aggiungere un responsabile materiale in qualsiasi momento, anche a chi ha votato o è già presente.

## What Changes

- Nuovo comando admin `/responsabile_extra`, in chat privata: sceglie tra i giocatori non ancora responsabili dell'ultimo allenamento tenuto e li aggiunge come extra, annunciandolo nel topic campo.
- Nessun controllo su voto o presenza: l'admin decide.

## Capabilities

### New Capabilities
- Nessuna.

### Modified Capabilities
- `equipment-duty`: aggiunta manuale di responsabili extra.

## Impact

- Codice: `features/equipment/handlers.py` (comando e pulsanti), `app.py` (menu), `features/roster/handlers.py` (aiuto); la persistenza `equipment_duties.extra` esiste già.
- Nessuna migrazione.
