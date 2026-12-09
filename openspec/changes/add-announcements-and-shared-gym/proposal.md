# Proposal

## Why

Il creatore del bot non ha un modo per avvisare la squadra delle novità del bot (o di altro) con la voce del bot: oggi deve scrivere a mano nel gruppo. In palestra spesso ci si allena insieme e una sola persona manda la foto: gli altri perdono la presenza o devono mandare una foto uguale.

## What Changes

- Nuovo comando `/annuncio`, solo in chat privata e solo per il creatore del bot (id Telegram in `.env`). Il bot chiede il testo, mostra l'anteprima con i pulsanti Pubblica / Annulla e pubblica l'annuncio nel topic generale, mantenendo la formattazione del testo.
- Chi non è il creatore riceve un messaggio di comando riservato. Con l'id non configurato il comando è disattivato.
- Palestra condivisa: se la didascalia della foto nel topic palestra tagga altri giocatori, la presenza va anche a loro, con le stesse regole (una al giorno, foto non inoltrata). Il bot conferma per chi ha segnato la presenza e dice quali tag non riconosce.
- Il bot salva lo username Telegram dei giocatori per riconoscere i tag `@username`.

## Capabilities

### New Capabilities
- `announcements`: annunci alla squadra pubblicati dal bot su richiesta del creatore.

### Modified Capabilities
- `gym-attendance`: la foto in palestra conta anche per i giocatori taggati nella didascalia.

## Impact

- Codice: nuova feature `features/announcements/` (handlers + register), `features/gym/handlers.py` (tag nella didascalia), `features/roster/service.py` (username), `config.py` (`owner_user_id`), `app.py` (registrazione feature), `.env.example`, README.
- Migrazione Alembic: colonna `players.username` nullable.
- Nessuna dipendenza nuova.
