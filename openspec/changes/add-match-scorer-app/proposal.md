# Proposal

## Why

Con `add-match-stats` le statistiche di gioco vivono nel DB, ma si inseriscono ancora nel Google Sheet e si importano. Serve inserirle direttamente: live a bordo campo, dove la rete è instabile, e dopo la partita guardando il video, dove si torna avanti e indietro sui punti.

## What Changes

- Una Telegram Mini App per gli admin, aperta dal bot in privato con `/partita`: crea una partita o ne riapre una, poi per ogni punto si segnano linea, giocatori in linea, eventi per giocatore e pull con tempo di volo.
- La Mini App funziona anche senza rete una volta aperta: salva tutto sul telefono e invia ogni punto appena la rete torna, senza perdere né duplicare dati.
- Un endpoint HTTP nel processo del bot riceve i dati; ogni richiesta è autenticata con la firma Telegram della Mini App e accettata solo da admin del gruppo.
- Si possono correggere partite già salvate, comprese quelle importate dal foglio (data, avversario, punti).

## Capabilities

### New Capabilities
- `match-scoring`: inserimento e correzione delle partite punto per punto dalla Mini App, con sincronizzazione offline e accesso solo admin.

### Modified Capabilities
- Nessuna (dipende dal modello e dalle regole di `match-stats`, change `add-match-stats`, che va implementata prima).

## Impact

- Codice: nuovo `features/scoring/` (endpoint, verifica firma, comando `/partita`), file statici della Mini App, `app.py` (avvio e stop del server HTTP), `config.py` (porta), `.env.example` (`WEBAPP_BASE_URL`).
- Dipendenze: `starlette` e `uvicorn` diventano dipendenze dirette (oggi già installate tramite `streamlit`).
- Deploy: `docker-compose.yml` pubblica la porta del bot su `127.0.0.1`; il reverse proxy inoltra `/app/` e `/api/` in HTTPS (obbligatorio per le Mini App). README aggiornato.
- Dopo il rilascio il Google Sheet non serve più per l'inserimento; `/importa_partite` resta per lo storico.
- Fuori scope: inserimento da parte di giocatori non admin, statistiche live per chi guarda, più persone che segnano la stessa partita in contemporanea.
