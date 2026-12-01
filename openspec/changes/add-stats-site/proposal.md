# Proposal

## Why

`/classifica` e `/stats` danno un messaggio Telegram lungo e senza storico per giocatore. La squadra vuole una pagina web con classifiche per periodo, lo storico di ogni giocatore e l'andamento nel tempo. Il piano iniziale l'aveva rimandato ("dashboard, in valutazione").

## What Changes

- Un sito in sola lettura, in italiano, servito da un secondo container sullo stesso VPS, con tre pagine:
  - **Presenze campo**: registro mensile navigabile, chi era presente a ogni allenamento, riepilogo per giocatore e di squadra;
  - **Presenze palestra**: registro mensile con "Pale 1" e "Pale 2" per settimana (obiettivo 2), riepilogo per giocatore e di squadra;
  - **Statistiche**: classifica campo e palestra e andamento settimanale, con filtri per periodo (anche mese corrente, mese scorso, stagione), giocatori e ordinamento;
  - più lo storico di ogni giocatore.
- Accesso con link segreto: l'URL contiene un token lungo (`/s/<token>/`). Senza token valido il sito risponde 404.
- `/sito` (privata, solo giocatori registrati): il bot manda il link.
- Esposizione: il container ascolta su `127.0.0.1:8090` del VPS; HTTPS e dominio li dà il reverse proxy già presente.

## Capabilities

### New Capabilities
- `stats-site`: sito statistiche e comando `/sito`.

### Modified Capabilities
- Nessuna.

## Impact

- Dipendenze: `streamlit` (porta con sé `pandas`, `pyarrow`, `altair`; immagine Docker più grande di circa 150 MB); `pandas-stubs` solo in sviluppo.
- Codice: `features/stats/service.py` (query per periodo, mese, settimana e giocatore), `features/stats/handlers.py` (`/sito`), nuovo pacchetto `dashboard/`; `config.py` (`STATS_TOKEN`, `STATS_BASE_URL`); `docker-compose.yml` (servizio `web`); README; `.env.example`.
- Nessuna migrazione.
- Reverse proxy: deve inoltrare i WebSocket (Streamlit li usa per ogni pagina).
- Fuori scope: login per utente, modifica dei dati dal sito, responsabili materiale e paste sul sito.
