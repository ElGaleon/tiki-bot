# ultimate-bot

Bot Telegram della squadra di ultimate frisbee. Vive in un gruppo con i topic e gestisce:

- presenze in campo con sondaggio per ogni allenamento (apertura alle 16:00 del giorno prima, 13:00 ping a chi non ha votato, 15:00 chiusura e scelta dei 4 responsabili materiale);
- scheda palestra (PDF o XLSX) caricata dai coach;
- presenze in palestra da foto (max 1 al giorno, obiettivo 2 a settimana); chi è taggato nella didascalia (`@username` o menzione) riceve anche lui la presenza;
- classifica, statistiche per periodo e riepilogo mensile con premiazione;
- auguri di compleanno e lista paste;
- sito statistiche in sola lettura, con link segreto (`/sito`);
- annunci alla squadra nel topic generale (`/annuncio`, solo il creatore del bot).

Le specifiche complete sono in `openspec/`.

## 1. Setup Telegram (una volta)

1. Crea il bot con [@BotFather](https://t.me/BotFather) (`/newbot`) e copia il token.
2. Su BotFather: `/setprivacy` → scegli il bot → **Disable**. Senza questo passaggio il bot non vede le foto della palestra.
3. Nel gruppo attiva i **Topic** (Impostazioni gruppo → Topic).
4. Aggiungi il bot al gruppo e rendilo **amministratore** con i permessi di gestire i messaggi, **fissare messaggi** (sondaggio in evidenza) e **invitare utenti**.
5. Crea il link d'invito con **Richiedi approvazione admin** attivo (Impostazioni gruppo → Inviti) e revoca i link vecchi. Chi lo usa entra solo dopo `/registrami`; i già registrati entrano subito.
6. Recupera l'id del gruppo (es. `-1001234567890`), per esempio inoltrando un messaggio del gruppo a [@RawDataBot](https://t.me/RawDataBot).

Coach e capitani sono gli **amministratori del gruppo**: niente altro da configurare.

## 2. Deploy sulla VPS

Requisiti: Docker con il plugin Compose.

```bash
git clone <url-del-repo> ultimate-bot && cd ultimate-bot
```

```bash
cp .env.example .env && nano .env   # BOT_TOKEN, GROUP_CHAT_ID e OWNER_USER_ID (il tuo id, per /annuncio)
```

```bash
mkdir -p data && sudo chown 1000:1000 data   # il container gira come utente 1000
```

```bash
docker compose up -d --build
```

```bash
docker compose logs -f bot web
```

All'avvio il container applica le migrazioni (`alembic upgrade head`) e avvia il bot in polling. Nei log compare un avviso se la privacy mode è ancora attiva o se il bot non è admin del gruppo.

### Sito statistiche (opzionale)

Il servizio `web` è una dashboard Streamlit con quattro pagine nella barra laterale: Statistiche (di default), Anno e Giocatore, filtrabili per persone e tipo evento, e Partite (classifica `+/-` delle statistiche di gioco e dettaglio punto per punto di ogni partita, filtrabile per tipo partita). Ascolta solo su `127.0.0.1:8090` e serve tutto sotto `/s/<STATS_TOKEN>/`: ogni altro percorso risponde 404. HTTPS e dominio li aggiunge il reverse proxy del VPS.

1. In `.env` imposta `STATS_BASE_URL` (es. `https://statistiche.example.com`) e `STATS_TOKEN`, generato così:

```bash
python3 -c "import secrets; print(secrets.token_urlsafe(32))"
```

2. Aggiungi il sottodominio al reverse proxy. Streamlit usa i WebSocket: Caddy li inoltra da solo, Nginx ha bisogno degli header `Upgrade`. Il token è nell'URL, quindi spegni i log degli accessi.

Caddy:

```
statistiche.example.com {
    reverse_proxy 127.0.0.1:8090
    header Referrer-Policy no-referrer
    header X-Robots-Tag "noindex, nofollow"
    log {
        output discard
    }
}
```

Nginx, nel `server` HTTPS del sottodominio:

```
access_log off;
add_header Referrer-Policy no-referrer always;
add_header X-Robots-Tag "noindex, nofollow" always;
location / {
    proxy_pass http://127.0.0.1:8090;
    proxy_http_version 1.1;
    proxy_set_header Upgrade $http_upgrade;
    proxy_set_header Connection "upgrade";
    proxy_set_header Host $host;
    proxy_read_timeout 86400;
}
```

3. `docker compose up -d --build`, poi in privata col bot: `/sito`.

Il link vale per tutta la squadra. Per revocarlo cambia `STATS_TOKEN` e riavvia: `docker compose up -d`. La dashboard usa circa 150–250 MB di RAM.

## 3. Primo utilizzo

1. In ciascun topic del gruppo, da admin: `/imposta_topic campo`, `/imposta_topic palestra`, `/imposta_topic generale`.
2. In chat privata col bot, da admin: `/ricorrenti` → ➕ Aggiungi → `mar 20:00-22:00 Parco Nord` → invia la posizione del campo o incolla un link Google Maps (serve per il meteo).
3. Ogni giocatore, coach e capitani compresi: `/registrami` in privata (nome, cognome, data di nascita).

## Comandi

| Dove | Comando | Chi |
|---|---|---|
| privata | `/start`, `/registrami`, `/annulla` | tutti |
| ovunque | `/allenamento oggi\|domani\|GG/MM/AAAA`, `/meteo [oggi\|domani\|GG/MM/AAAA]` | tutti |
| ovunque | `/classifica`, `/stats GG/MM/AAAA GG/MM/AAAA`, `/paste`, `/scheda` | tutti |
| privata | `/sito` | giocatori registrati |
| topic | `/imposta_topic campo\|palestra\|generale\|passaggi` | admin |
| privata | `/stagione`, `/ricorrenti`, `/allenamento_extra`, `/modifica_allenamento`, `/annulla_allenamento` | admin |
| privata | `/presenze`, `/palestra_correggi`, `/scheda_aggiungi`, `/giocatori`, `/registrazioni` | admin |
| privata | `/paste_aggiungi`, `/paste_fatto` | admin |
| privata | `/importa_partite` | admin |
| privata | `/partita` | admin |
| privata | `/annuncio` (non nel menu) | creatore del bot (`OWNER_USER_ID`) |

Un tag `@username` nella foto della palestra funziona solo se il bot conosce già lo username del compagno (dopo un suo voto, una sua foto o la registrazione); altrimenti il bot lo segnala.

### Statistiche di gioco

Le statistiche di gioco (mete, assist, difese, errori, pull) si importano dal Google Sheet delle statistiche: File → Scarica → Microsoft Excel (.xlsx), poi in privata col bot `/importa_partite` e invia il file (massimo 10 MB). Si può ripetere: ogni foglio sostituisce la partita importata prima dallo stesso foglio.

- `All_<ggmmaa>` diventa un allenamento; `Amichevole_<Avversario>` un'amichevole; ogni altro `<Torneo>_<Avversario>` una partita di torneo. `Legenda`, `Stats` e `Roster` non si importano.
- Le partite di torneo non hanno la data nel nome: prendono quella dell'allenamento precedente più vicino e il bot le elenca come «data stimata».
- I nomi del foglio («Cognome Nome», il suffisso «(E)» si ignora) devono corrispondere a giocatori registrati: gli altri vengono elencati con gli eventi saltati.
- `/mie_stats` mostra anche le statistiche di gioco della stagione; la pagina Partite del sito tutte le statistiche, per qualunque periodo.

#### Segnare le partite dal telefono (opzionale)

`/partita` (coach e capitani, in privata) apre una Mini App Telegram per segnare una partita punto per punto: presenti, linea, eventi per giocatore, pull e hang-time. Serve a bordo campo e dopo, rivedendo il video. Si procede a passi: tipo di partita, presenti, punti; alla fine «Chiudi partita» mostra il riepilogo con le statistiche per giocatore. Per un allenamento propone come presenti chi era presente al sondaggio del campo di quel giorno e li divide in chiari contro scuri; il punteggio è per squadra.

1. Il bot serve app e API sulla porta `127.0.0.1:8091`. Aggiungi un sottodominio HTTPS al reverse proxy e imposta in `.env` `WEBAPP_BASE_URL` (es. `https://partite.example.com`). Senza `WEBAPP_BASE_URL` il server non parte e `/partita` lo dice.

Caddy:

```
partite.example.com {
    reverse_proxy /app* 127.0.0.1:8091
    reverse_proxy /api/* 127.0.0.1:8091
}
```

Nginx:

```
location /app/ { proxy_pass http://127.0.0.1:8091; proxy_set_header Host $host; }
location /api/ { proxy_pass http://127.0.0.1:8091; proxy_set_header Host $host; }
```

2. `docker compose up -d --build`.

Apri l'app prima della partita, con la rete: poi funziona anche offline e invia i punti appena torna la connessione (il contatore in basso mostra quanti sono in attesa). Una sola persona segna ogni partita. Ogni richiesta è firmata da Telegram e il bot ricontrolla che chi la invia sia ancora admin.

Fanno fede le presenze salvate dal bot. Le correzioni dei coach non compaiono nel sondaggio Telegram, ma sono incluse in `/classifica`.

## Aggiornamento, backup, rollback

```bash
cp data/bot.db data/bot.db.$(date +%F).bak   # backup prima di ogni aggiornamento
```

```bash
git pull && docker compose up -d --build
```

Rollback: ripristina il backup e torna alla versione precedente.

```bash
docker compose down && cp data/bot.db.<data>.bak data/bot.db && git checkout <tag-precedente> && docker compose up -d --build
```

## Sviluppo locale

```bash
uv sync
```

```bash
uv run alembic upgrade head && uv run python -m ultimate_bot
```

```bash
uv run ruff check && uv run ruff format --check && uv run mypy src tests && uv run pytest
```

Usa un **gruppo Telegram di test** e un bot separato, mai il gruppo reale della squadra.
