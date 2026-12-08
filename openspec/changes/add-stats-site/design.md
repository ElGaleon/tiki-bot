# Design

## Context

- `stats/service.py::compute` calcola già presenze campo e palestra per periodo; il criterio "allenamento tenuto" (non annullato, passato o con sondaggio chiuso) va riusato, non duplicato.
- Sul VPS girano altri servizi dietro un reverse proxy esistente con HTTPS.
- Scelta dell'utente: dashboard in Streamlit.

## Decisions

### Processo separato
- Servizio `web` in `docker-compose.yml`, stessa immagine del bot (`image: ultimate-bot`), entrypoint `python -m ultimate_bot.dashboard`. Un crash del sito non ferma il bot e viceversa. Le migrazioni restano solo al bot.
- La dashboard fa solo `SELECT` sullo stesso file SQLite (volume `./data`), riusando i service async: ogni lettura apre un engine, esegue con `asyncio.run` e lo chiude (gli script Streamlit sono sincroni).
- Porta pubblicata solo su `127.0.0.1:8090`: raggiungibile solo dal reverse proxy.

### Accesso con link segreto
- `STATS_TOKEN` in `.env`, almeno 32 caratteri; il launcher non parte senza.
- Il launcher avvia Streamlit con `server.baseUrlPath = s/<token>`: tutta l'app (pagine, file statici, WebSocket) vive sotto `/s/<token>/`, ogni altro path risponde 404. Il token passa per variabile d'ambiente (`STREAMLIT_SERVER_BASE_URL_PATH`), non sulla riga di comando.
- `client.showErrorDetails = none` e `client.toolbarMode = viewer`: niente traceback né menu sviluppatore ai visitatori; `browser.gatherUsageStats = false`.
- `Referrer-Policy: no-referrer`, `X-Robots-Tag: noindex` e log degli accessi spento li mette il reverse proxy (esempio nel README): Streamlit non permette header personalizzati.
- Rotazione: si cambia `STATS_TOKEN` e si riavvia.
- `/sito` risponde solo in privato e solo ai registrati.

### Pagine
- Stessa struttura del vecchio sito su Google Sheets (`ElGaleon/attendance-stats`): un solo script, barra laterale con `st.radio` "Pagina" (Statistiche di default, Anno, Giocatore), `st.multiselect` "Persone" e "Tipo evento".
- Statistiche: periodo "Ultime N settimane" (`st.number_input`, default 4), "Range date" (`st.date_input`) o "Tutta la stagione"; sempre tagliato sulla stagione con `counting_period`. Anno e Giocatore usano tutta la stagione (senza stagione: l'ultimo anno).
- Anno: `st.multiselect` "Settimane" (default ultime 4) filtra le colonne; le percentuali a destra restano di tutta la stagione.

### Eventi
- Tutte le pagine lavorano su un `DataFrame` lungo costruito da `dashboard/data.py::load_events`: una riga per giocatore ed evento contato (`player_id`, `Giocatore`, `Data`, `Settimana`, `Tipo`, `Evento`, `ordine`, `Presente`). Percentuali = presenze / eventi, come nel vecchio sito.
- Allenamenti: `stats.held_sessions` (stesso criterio "tenuto" di `/stats`) e `stats.field_answers`; senza risposta = assente.
- Palestra: due eventi "Pal" per settimana ISO con il giovedì nel periodo (obiettivo 2); il k-esimo è presente con almeno k check-in. Un "Pal" mancato conta come assenza a settimana finita per tutti, come `/stats`; nella settimana in corso contano solo i "Pal" fatti.
- Registrazione: `joined_on` non conta sul sito; ogni allenamento tenuto e ogni settimana finita contano per tutti, come `/stats`. Una cella senza casella nella griglia Anno è solo un "Pal" della settimana in corso non ancora fatto.
- Differenza da `/stats`: `/stats` ignora i check-in della settimana in corso; il sito li conta, come il vecchio foglio. Le presenze assolute coincidono.

### Tabelle e grafici
- Funzioni pure in `dashboard/data.py` (testabili senza Streamlit): `summary_table`, `kind_table`, `year_matrix`, `year_columns`, `pie_frame`, `player_events`.
- Percentuali colorate: verde da 78%, giallo da 63%, rosso sotto (`Styler` di pandas).
- Griglia Anno in HTML (`st.markdown`): nomi fissi a sinistra, percentuali fisse a destra, bordo a inizio settimana; i nomi passano da `html.escape`.
- Torte Altair giocatore contro squadra, presenze `#2a78d6`, assenze grigio.
- Periodo massimo 366 giorni.

## Risks / Trade-offs

- [RAM: Streamlit usa 150–250 MB] → Accettato dall'utente in cambio di filtri e grafici interattivi.
- [Tutta la stagione in memoria] → Poche decine di giocatori × ~150 eventi: qualche migliaio di righe, si ricarica a ogni interazione senza cache.
- [WebSocket dietro proxy] → Caddy li inoltra da solo; per Nginx servono gli header `Upgrade`/`Connection` (README).
- [Link inoltrato fuori squadra] → Rotazione del token; i dati esposti sono nomi e presenze, niente date di nascita.
