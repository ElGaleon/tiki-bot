# Proposal

## Why

Le statistiche di gioco (mete, assist, difese, errori, pull) oggi vivono in un Google Sheet ("Stats - Prima Maschile"): un foglio per ogni allenamento o partita, formule fragili e lente, nomi scritti a mano, nessun legame con giocatori e presenze del bot. Portarle nel DB del bot le rende la stessa fonte di verità delle presenze e le mostra in `/mie_stats` e sul sito.

## What Changes

- Nuovo modello dati per le partite: partita (allenamento, torneo o amichevole), punti, giocatori in linea per punto, eventi per giocatore e punto con i codici della legenda attuale (M, A, D, S, F, ES, R, E, EG), pull con tempo di volo.
- Calcolo delle statistiche come nel foglio `Stats`: `+`, `-`, `+/-`, conteggi per codice, medie per partita giocata, punti giocati, media hang-time dei pull, filtrabili per tipo di partita e periodo.
- Import una tantum (ripetibile) del file `.xlsx` esportato dal Google Sheet: i fogli partita e allenamento diventano partite nel DB; i nomi si associano ai giocatori registrati, quelli non trovati sono segnalati e saltati, senza bloccare l'import.
- `/mie_stats` aggiunge le statistiche di gioco del giocatore nella stagione.
- Sito Streamlit: nuova pagina "Partite" con classifica `+/-` e dettaglio per partita.
- L'inserimento live e da video arriva con la change `add-match-scorer-app`; fino ad allora il foglio resta lo strumento di inserimento e l'import lo porta nel DB.

## Capabilities

### New Capabilities
- `match-stats`: registro delle partite punto per punto, calcolo delle statistiche di gioco, import dal foglio, visualizzazione in `/mie_stats` e sul sito.

### Modified Capabilities
- Nessuna.

## Impact

- DB: quattro tabelle nuove con migrazione Alembic.
- Codice: nuovo `features/matches/` (`service.py`, `importer.py`), `features/stats/` (`/mie_stats`), `dashboard/` (pagina "Partite"), `config.py` (codici e pesi).
- Dipendenze: `openpyxl` per leggere l'`.xlsx`.
- Il foglio `Roster` (presenze per allenamento) non si importa: le presenze sono già nel DB del bot.
- Fuori scope: inserimento dei dati da Telegram (change `add-match-scorer-app`), giocatori esterni senza Telegram, punteggio degli avversari oltre a quello derivato dai punti.
