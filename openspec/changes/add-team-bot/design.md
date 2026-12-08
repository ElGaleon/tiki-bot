# Design

## Context

Repository vuoto: si parte da zero (motivazione in proposal.md). Vincoli che modellano il design:

- **Gruppo forum.** I topic si identificano con `message_thread_id`. Il bot deve essere admin. Con la privacy mode attiva non vede le foto, quindi va disattivata in BotFather.
- **Membri.** La Bot API non elenca i membri del gruppo. Il bot conosce una persona solo quando interagisce: `/registrami`, un voto, una foto. Elenca solo gli admin, con `getChatAdministrators`.
- **Sondaggi nativi.** Se non anonimi, generano update `poll_answer` con `user` e `poll_id`. Un sondaggio chiuso (`stopPoll`) non si può modificare: le correzioni degli admin non compaiono nel sondaggio.
- **Messaggi cancellati.** Telegram non notifica il bot quando un messaggio viene cancellato.
- **Hosting.** Una VPS con un unico processo sempre attivo. I riavvii vanno tollerati.
- **Fuso orario.** Tutte le date e gli orari sono in `Europe/Rome`.

## Goals / Non-Goals

**Goals:**
- Un processo, un DB SQLite, codice modulare per feature, facile da testare in locale e da deployare sulla VPS.
- DB come unica fonte di verità per presenze e statistiche. Sondaggi e messaggi sono solo interfaccia.
- Job schedulati idempotenti e recuperabili dopo un riavvio.

**Non-Goals:**
- Webhook, HTTPS, dominio. Si usa il polling.
- Più gruppi o più squadre. Il bot è legato a un solo `GROUP_CHAT_ID`.
- Dashboard web (Streamlit): rimandata. Lo schema del DB resta leggibile da un futuro processo in sola lettura.
- Opzione "forse" nel sondaggio. Le opzioni sono solo Presente e Assente; chi non risponde conta come assente.

## Decisions

### Stack
- **Python 3.12, `python-telegram-bot` v21+ con extra `job-queue`.** Libreria async matura, con supporto nativo a topic, poll, `ConversationHandler` e `JobQueue` (APScheduler). Alternative scartate:
  - aiogram: valido, ma PTB ha documentazione e JobQueue integrati più adatti a un progetto singolo.
  - Telethon: è un client MTProto, non serve.
- **SQLAlchemy 2 async + `aiosqlite` + Alembic.** Modelli tipizzati e migrazioni versionate, necessarie per evolvere lo schema sulla VPS senza perdere dati. Alternativa scartata: `sqlite3` con SQL a mano, più leggero ma senza migrazioni né tipi.
- **`pydantic-settings`** per la configurazione da env/`.env`, con validazione all'avvio.
- **`httpx`** (già dipendenza di PTB) per Open-Meteo.
- **`uv`** per dipendenze e lockfile. **`ruff`** per lint e format, **`mypy --strict`**, **`pytest` + `pytest-asyncio`** per i test.

### Struttura modulare
```
src/ultimate_bot/
  __main__.py          # entrypoint: build app, run_polling
  config.py            # Settings (pydantic-settings) + costanti orari
  app.py               # build_application(): DB, Defaults(tz), error handler, register()
  db/
    base.py            # engine, async_sessionmaker
    models.py          # modelli ORM
  core/
    auth.py            # is_admin(user_id) con cache TTL su getChatAdministrators
    chat_guard.py      # filtri: solo GROUP_CHAT_ID o chat privata
    timeutil.py        # now_rome(), settimane ISO, regola del giovedì
    mention.py         # menzione HTML escaped (tg://user?id=)
  features/
    roster/            # handlers.py, service.py
    topics/
    schedule/
    field_attendance/
    gym/
    stats/
    birthdays/
    pastry/
    weather/           # client Open-Meteo (solo service)
migrations/            # alembic
tests/
```
- Ogni feature espone `register(app: Application) -> None`.
- `handlers.py` contiene solo l'adattamento Telegram: parsing degli update, risposta, tastiere.
- `service.py` contiene la logica di dominio e l'accesso al DB. Riceve un `AsyncSession` e non dipende da Telegram, così è testabile con SQLite in memoria.
- Il `sessionmaker` vive in `app.bot_data`.

### Modello dati
| Tabella | Campi principali |
|---|---|
| `players` | `id`, `telegram_user_id` (unique), `first_name`, `last_name`, `birthdate` (nullable), `registered` (bool), `joined_on` (primo giorno noto al bot, base delle percentuali) |
| `topics` | `key` (`campo`/`palestra`/`generale`, PK), `thread_id` |
| `recurring_trainings` | `id`, `weekday`, `start_time`, `location_name`, `lat`, `lon`, `active` |
| `training_sessions` | `id`, `date`, `start_time`, `location_name`, `lat`, `lon`, `recurring_id` (nullable), `status` (`scheduled`/`cancelled`), `modified` (bool), `poll_id`, `poll_message_id`, `poll_closed` |
| `field_attendance` | PK(`session_id`, `player_id`), `present` (bool), `source` (`poll`/`admin`), `updated_at`, `updated_by` |
| `gym_checkins` | PK(`player_id`, `date`), `message_id` (nullable), `source` (`photo`/`admin`) |
| `pastry_duty` | `id`, `player_id`, `reason`, `created_on`, `created_by`, `done_at` (nullable) |

Vincoli:
- Unique(`recurring_id`, `date`) su `training_sessions`.
- La PK di `gym_checkins` impone "max 1 palestra al giorno" a livello di DB.

### Calendario campo
- Un job giornaliero alle 00:05 materializza le sessioni dei prossimi 14 giorni dalle ricorrenze. È idempotente grazie all'unique.
- Variazioni e annullamenti agiscono sulla riga `training_sessions` della data (`modified = true`).
- Se si modifica una ricorrenza, cambiano solo le sessioni future non `modified`.
- Gli allenamenti extra sono sessioni con `recurring_id = NULL`.

### Sondaggio campo
- **16:00 del giorno prima:** per ogni sessione `scheduled` di domani il bot invia nel topic campo (finestra del sondaggio: dalle 16:00 del giorno prima alle 15:00 del giorno, `poll_window_open(day, at)`):
  1. un messaggio info con orario, luogo, meteo e lista paste;
  2. il sondaggio nativo (`is_anonymous=False`, opzioni `✅ Presente` / `❌ Assente`).
  Salva `poll_id` e `poll_message_id` nel DB, non in memoria: così le risposte restano agganciate alla sessione dopo un riavvio.
- **Risposte (`poll_answer`):**
  - un voto fa un upsert in `field_attendance` con `source=poll`;
  - un voto ritirato (opzioni vuote) cancella la riga;
  - una riga con `source=admin` non viene sovrascritta da un voto.
- **13:00:** un solo messaggio nel topic campo menziona i giocatori registrati che non hanno risposto.
- **15:00:** `stopPoll` e `poll_closed = true`. Le risposte che arrivano dopo vengono ignorate.
- **Catch-up all'avvio:** ogni sessione la cui finestra è aperta (oggi prima delle 15:00, domani dalle 16:00) e senza sondaggio riceve il sondaggio. Se sono passate le 15:00 e il sondaggio è ancora aperto, lo chiude.
- **Sessione extra creata con la finestra già aperta:** il sondaggio parte subito.
- **Passaggi:** il messaggio passaggi resta alle 07:00 del giorno dell'allenamento (`CARPOOL_OPEN_AT`).
- **Annullamento:** se il sondaggio è aperto, il bot lo chiude e pubblica un avviso nel topic campo. Le sessioni annullate non contano nelle statistiche.

### Correzioni admin in chat privata
- Il flusso usa `ConversationHandler` e tastiere inline: `/presenze`, poi la sessione, poi i giocatori con un toggle ✅/❌. Lo stesso schema vale per `/palestra_correggi` (giocatore, poi data).
- `callback_data` è compatta (es. `fa:<session_id>:<player_id>`) per stare nei 64 byte.
- `is_admin` viene verificato a ogni callback, non solo all'apertura: i permessi possono cambiare a metà conversazione.

### Ruoli
`is_admin(user_id)` interroga `getChatAdministrators(GROUP_CHAT_ID)` e tiene il risultato in cache per 5 minuti. Gli admin anonimi nel gruppo non sono identificabili, quindi i comandi admin si usano in chat privata.

### Palestra
- Una foto nel topic palestra (non inoltrata e non dal bot stesso) registra un `gym_checkin` per la data Rome del messaggio. Se ne esiste già uno per quel giorno, nessun effetto.
- Il bot conferma il primo check-in del giorno con la reazione 🔥 (`setMessageReaction`).
- **Settimana:** ISO, da lunedì a domenica. Obiettivo 2 a settimana. Il valore conteggiato per settimana è `min(checkin, 2)`.
- **Percentuale su un intervallo:** somma dei valori conteggiati diviso `2 × settimane conteggiate`. Una settimana è conteggiata se:
  - il suo giovedì cade nell'intervallo (regola ISO, evita le settimane spezzate a cavallo dei mesi);
  - è già terminata;
  - non precede la settimana di registrazione del giocatore.
- Senza settimane conteggiate la percentuale è `n/d`.
- La classifica usa il numero assoluto di check-in con data nell'intervallo.

### Statistiche
- **Campo, valore assoluto:** sessioni con `present = true`.
- **Campo, percentuale:** presenze diviso sessioni non annullate tenute nell'intervallo, dalla data di registrazione in poi.
- **Riepilogo mensile:** il giorno 1 alle 09:00 nel topic generale, per il mese precedente. I vincitori sono i giocatori con il valore assoluto massimo, uno per il campo e uno per la palestra. In caso di pari merito vincono tutti. Se il massimo è 0, nessun vincitore.

### Compleanni e paste
- Un job alle 09:00 fa gli auguri nel topic generale e aggiunge `pastry_duty(reason="compleanno")`.
- Il 29/02 si festeggia il 28/02 negli anni non bisestili.
- La lista paste aperta (`done_at IS NULL`) compare nel messaggio info del sondaggio campo.

### Meteo
- Open-Meteo `/v1/forecast` con dati orari per `lat`/`lon` all'ora della sessione: temperatura, probabilità di pioggia e `weathercode` tradotto in emoji.
- Timeout di 5 secondi. Se la chiamata fallisce, il messaggio esce senza meteo e l'errore va nei log.

### Registrazione
- `/registrami` funziona solo in chat privata. Nel gruppo il bot risponde con un deep link `t.me/<bot>?start=registrami`.
- Una conversazione chiede nome, cognome e data `GG/MM/AAAA`. Validazione:
  - nomi di 1-50 caratteri, con spazi esterni rimossi;
  - data reale, età tra 5 e 100 anni.
- Ripetere `/registrami` sovrascrive i dati.
- Chi vota o manda una foto senza essere registrato viene creato in automatico con il nome dell'account Telegram e `registered = false`. Le sue presenze contano comunque.

### Comandi
| Dove | Comando | Chi |
|---|---|---|
| privata | `/start`, `/registrami` | tutti |
| gruppo/privata | `/classifica`, `/stats GG/MM/AAAA GG/MM/AAAA`, `/paste` | tutti |
| topic | `/imposta_topic campo\|palestra\|generale` | admin |
| privata | `/ricorrenti`, `/allenamento_extra`, `/modifica_allenamento`, `/annulla_allenamento` | admin |
| privata | `/presenze`, `/palestra_correggi`, `/giocatori` (modifica dati) | admin |
| privata | `/paste_aggiungi`, `/paste_fatto` | admin |

### Trasversali
- **Filtri:** il bot ignora gli update da chat diverse dal gruppo configurato e dalle chat private.
- **Formattazione:** messaggi in `ParseMode.HTML`, con escaping (`html.escape`) di ogni testo inserito dagli utenti.
- **Fuso orario:** `Defaults(tzinfo=ZoneInfo("Europe/Rome"))`. Tutti i job usano `run_daily` o `run_monthly` con orari tz-aware.
- **Errori:** un error handler globale registra le eccezioni con `logging`. Il token non compare mai nei log.
- **Orari fissi** (07:00, 13:00, 15:00, 09:00, 00:05) come costanti in `config.py`, non variabili d'ambiente.

## Risks / Trade-offs

- [Il sondaggio nativo non mostra le correzioni admin] → Il messaggio info dice che fa fede la classifica, e `/classifica` legge dal DB.
- [Foto cancellate non rilevate, foto vecchie riusate] → Correzione admin con `/palestra_correggi`. Le foto inoltrate sono ignorate.
- [Privacy mode attiva o bot non admin: nessuna foto e nessun ruolo] → All'avvio il bot verifica il proprio status admin con `getChatMember` e lo segnala nei log. Il README riporta i passi in BotFather.
- [Riavvio durante la finestra del sondaggio] → Catch-up all'avvio, `poll_id` salvato nel DB.
- [Il ping delle 13:00 vede solo chi è noto al bot] → Fino a quando qualcuno non vota, manda una foto o si registra, il bot non sa che esiste.
- [SQLite e scritture concorrenti] → Processo unico e transazioni brevi. Volume Docker persistente, backup con copia del file.
- [Il riepilogo del giorno 1 esclude una settimana di palestra non ancora finita] → Accettato: è la regola del giovedì; i valori assoluti sono comunque completi.

## Migration Plan

1. Su BotFather: creare il bot e disattivare la privacy mode (`/setprivacy` → Disable).
2. Aggiungere il bot al gruppo di test con i topic attivi e renderlo admin, con i permessi per gestire messaggi e reazioni.
3. Sulla VPS: `git clone`, `cp .env.example .env` (`BOT_TOKEN`, `GROUP_CHAT_ID`), poi `docker compose up -d --build`. L'entrypoint esegue `alembic upgrade head` prima del bot.
4. Nel gruppo: lanciare `/imposta_topic` in ciascun topic. In privata: `/ricorrenti` per inserire gli allenamenti.
5. Rollback: prima di ogni aggiornamento copiare `data/bot.db`, poi `git checkout <tag precedente>` e `docker compose up -d --build`.
