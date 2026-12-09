# Proposal

## Why

I coach e i capitani vogliono sapere chi ha completato la registrazione (nome, cognome, data di nascita) e chi no, per sollecitare i ritardatari. Oggi lo vedono solo aprendo i giocatori uno a uno in `/giocatori`.

## What Changes

- Nuovo comando admin in chat privata `/registrazioni`: elenco dei registrati e dei non registrati, per cognome, con il conteggio. I non registrati sono menzionati, così il coach li apre con un tocco.
- L'elenco contiene solo i giocatori che il bot conosce (registrati, o che hanno votato un sondaggio o postato in palestra). Telegram non permette ai bot di elencare i membri del gruppo.

## Capabilities

### New Capabilities
- Nessuna.

### Modified Capabilities
- `team-roster`: nuovo requisito sullo stato delle registrazioni.

## Impact

- Codice: `features/roster/handlers.py`, menu comandi in `app.py`, README.
- Nessuna migrazione.
