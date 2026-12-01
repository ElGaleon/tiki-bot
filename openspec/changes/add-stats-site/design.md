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
- `st.navigation` con menu in alto: "Presenze campo" (default), "Presenze palestra", "Statistiche", "Giocatore".
- Presenze campo e palestra condividono il mese scelto (`st.session_state`), con bottoni mese precedente/successivo; il successivo è disattivato nel mese corrente. `?mese=AAAA-MM` imposta il mese all'apertura; mese non valido o futuro → mese corrente.
- Statistiche: scorciatoie periodo (mese corrente, mese scorso, stagione, personalizzato con `st.date_input`), `st.multiselect` giocatori (vuoto = tutti), ordinamento per presenze, percentuale o nome. Grafici calcolati solo sui giocatori filtrati.
- Giocatore: scelta del giocatore e del periodo, storico allenamenti e giorni di palestra.

### Tabelle e grafici
- Le tabelle sono `DataFrame` costruiti da funzioni pure in `dashboard/data.py` (testabili senza Streamlit) e mostrati con `st.dataframe`, colonna dei nomi fissa.
- Registro campo: una colonna per allenamento tenuto (✅ / vuoto), poi "Totale" e "%", ultima riga "Squadra" con i presenti per allenamento, il totale e la presenza di gruppo.
- Registro palestra: per ogni settimana ISO del mese (giovedì nel mese) due colonne "Pale 1" e "Pale 2" con il giorno del primo e secondo check-in ("+n" per gli extra), poi "Check-in" e "Obiettivo"; riga "Squadra" con quanti hanno almeno 1 / 2 check-in per settimana, il totale e l'obiettivo di gruppo.
- Riepilogo per giocatore dai valori di `compute` sul mese, così coincide con `/stats`. Presenza di gruppo = somma presenze / somma allenamenti dovuti; obiettivo di gruppo = media delle % dei giocatori che ne hanno una.
- Grafici: `st.bar_chart` per settimana, una serie per grafico (campo e palestra separati, mai doppio asse), colore `#2a78d6` (slot 1 della palette di riferimento).
- Periodo massimo 366 giorni.

## Risks / Trade-offs

- [RAM: Streamlit usa 150–250 MB] → Accettato dall'utente in cambio di filtri e grafici interattivi.
- [WebSocket dietro proxy] → Caddy li inoltra da solo; per Nginx servono gli header `Upgrade`/`Connection` (README).
- [Link inoltrato fuori squadra] → Rotazione del token; i dati esposti sono nomi e presenze, niente date di nascita.
