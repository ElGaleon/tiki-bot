# Proposal

## Why

La squadra di ultimate frisbee gestisce le presenze in campo e in palestra, i compleanni e la lista paste a mano. Il gruppo Telegram è diviso in topic. Un bot dentro il gruppo può fare tutto questo in automatico e dare statistiche affidabili a coach e capitani. Per partire serve un MVP completo da provare sulla VPS della squadra.

## What Changes

- Nuovo bot Telegram in Python, modulare, che gira in polling su una VPS (Docker).
- Registro giocatori: `/registrami` in chat privata raccoglie nome, cognome e data di nascita. Vale per tutti, coach e capitani inclusi.
- Ruoli: coach e capitani sono gli admin del gruppo Telegram.
- Configurazione topic: un admin associa ogni topic (campo, palestra, generale) con un comando lanciato dentro il topic stesso.
- Allenamenti in campo:
  - Calendario ricorrente con variazioni puntuali: sposta, annulla, extra. Possono farle solo gli admin.
  - Ogni giorno con allenamento il bot pubblica alle 07:00 un sondaggio nativo non anonimo nel topic campo. Il messaggio include il meteo e il promemoria paste.
  - Alle 13:00 il bot fa un ping a chi non ha ancora risposto.
  - Alle 15:00 il sondaggio chiude.
  - Gli admin possono correggere le presenze in chat privata, in qualsiasi momento, anche dopo la chiusura.
- Palestra:
  - Ogni foto inviata nel topic palestra conta 1 presenza, al massimo 1 al giorno per atleta.
  - L'obiettivo è 2 palestre a settimana. La percentuale ha un tetto del 100% per settimana. La classifica mostra il numero assoluto.
  - Gli admin possono correggere le presenze in palestra.
- Statistiche:
  - `/classifica` del mese corrente.
  - `/stats` su un intervallo di date.
  - Riepilogo mensile automatico che premia il giocatore o i giocatori più presenti in campo e in palestra.
- Compleanni: auguri automatici nel topic generale. Chi compie gli anni entra nella lista paste.
- Lista paste:
  - Ingresso automatico per compleanno.
  - Gli admin aggiungono persone per penitenza e le rimuovono quando hanno portato le paste.
  - Il promemoria esce insieme al sondaggio del campo.

## Capabilities

### New Capabilities
- `team-roster`: registrazione dei giocatori (nome, cognome, data di nascita), modifica da parte degli admin, riconoscimento di coach e capitani tramite gli admin del gruppo.
- `group-topics`: associazione dei topic del gruppo forum (campo, palestra, generale) e limitazione del bot al gruppo configurato.
- `field-training-schedule`: allenamenti ricorrenti, variazioni, allenamenti extra e annullamenti gestiti dagli admin.
- `field-attendance`: sondaggio giornaliero 07:00-15:00 con meteo, ping ai non votanti, conteggio delle risposte, correzioni degli admin in chat privata.
- `gym-attendance`: conteggio delle presenze in palestra da foto (max 1 al giorno), obiettivo settimanale, correzioni degli admin.
- `attendance-stats`: classifica mensile, statistiche per intervallo, riepilogo e premiazione di fine mese.
- `birthdays`: auguri di compleanno automatici nel gruppo.
- `pastry-duty`: lista di chi deve portare le paste, con ingressi automatici e manuali e promemoria agli allenamenti.

### Modified Capabilities
- Nessuna: il progetto parte da zero.

## Impact

- Nuovo codice: pacchetto Python `src/ultimate_bot/` con un modulo per ogni feature, più test e migrazioni del DB.
- Dipendenze: `python-telegram-bot[job-queue]`, `SQLAlchemy` 2 (async) con `aiosqlite`, `alembic`, `pydantic-settings`, `httpx`. Per lo sviluppo: `pytest`, `pytest-asyncio`, `ruff`, `mypy`. Gestione con `uv`.
- Servizi esterni: Telegram Bot API e Open-Meteo (gratuito, senza chiave API).
- Configurazione Telegram, da fare a mano:
  - gruppo con topic attivi;
  - bot admin del gruppo;
  - privacy mode disattivata in BotFather.
- Deploy: Docker Compose sulla VPS, con il file SQLite su un volume persistente.
- Fuori scope: dashboard Streamlit (in valutazione per dopo), pagamenti, certificati medici.
