# Proposal

## Why

Durante l'allenamento chi ha il telefono in mano non è sempre il coach o un capitano. Le statistiche di una partita di allenamento devono poterle segnare tutti.

## What Changes

- `/partita` e l'API della Mini App sono usabili da ogni giocatore registrato mentre c'è un allenamento al campo: da 30 minuti prima dell'inizio a 1 ora dopo la fine (due ore di durata se manca l'orario di fine).
- Fuori da quella finestra restano riservati a coach e capitani.
- Durante l'allenamento la Mini App propone "Partita di allenamento" e salta il passo di configurazione (tipo e data sono noti).
- Se l'accesso viene revocato con modifiche ancora in coda, la Mini App le tiene sul telefono invece di scartarle.

## Capabilities

### New Capabilities
- Nessuna.

### Modified Capabilities
- `match-scoring`: accesso aperto ai giocatori registrati durante l'allenamento.

## Impact

- Codice: `features/matches/service.py` (finestra), `features/scoring/{api,handlers}.py`, Mini App `static/index.html`, `config.py` (costanti), menu comandi.
- Chi è nella finestra può leggere e modificare anche le partite recenti salvate da altri: accettato.
- Nessuna migrazione.
