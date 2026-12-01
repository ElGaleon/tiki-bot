# Design

## Context

Motivazione in proposal.md. Punti di aggancio verificati nel codice:

- **Orologio:** tutto il codice passa da `core/timeutil.now()` e `utcnow_naive()`, che chiamano `datetime.now(...)` nel modulo `timeutil`. Nessun altro modulo legge l'ora di sistema.
- **Telegram:** `ApplicationBuilder.request(BaseRequest)` permette di sostituire il livello HTTP. `BaseRequest.do_request(url, method, request_data)` riceve il metodo della Bot API nell'URL e i parametri in `request_data.parameters`, e restituisce `(status, bytes JSON)`.
- **Job:** `Job.run(application)` esegue un job subito, con un `CallbackContext` vero. I job hanno nomi stabili (`poll_open`, `poll_ping`, `poll_close`, `materialize`, `poll_catch_up`, `carpool_open`, `carpool_catch_up`, `carpool-close-<id>`, `birthdays`, `monthly_summary`).
- **Admin:** `AdminCache` accetta un `clock` iniettabile e usa `getChatAdministrators`.
- **HTTP esterno:** meteo e link Maps usano `AppContext.http`, sostituibile con un `httpx.AsyncClient` con `MockTransport`.
- **DB:** `create_engine` gestisce SQLite su file; un file in `tmp_path` permette anche il test di riavvio (seconda `Application` sullo stesso DB).
- `build_application(settings)` oggi costruisce l'`ApplicationBuilder` internamente: serve un parametro per passare il `request`.

## Goals / Non-Goals

**Goals:**
- Ogni scenario delle spec ha almeno un test che passa dall'`Application` vera: update → filtri → handler → service → DB → chiamate alla Bot API.
- I test premono i pulsanti realmente mostrati (letti dal `reply_markup` registrato), non `callback_data` scritti a mano: così bug come `cp:j:<id>` emergono.
- Un test di copertura impedisce che uno scenario nuovo nelle spec resti senza test.
- Suite veloce (nessuna rete, nessun `sleep`).

**Non-Goals:**
- Verificare l'aspetto grafico dei messaggi in Telegram.
- Testare APScheduler: i job si lanciano a comando, non si aspetta l'orario.

## Decisions

### Iniezione del `request`
`build_application(settings, request: BaseRequest | None = None)`: se presente, `builder.request(request)`. Alternativa scartata: sostituire `app.bot._request` dopo la build, che dipende da attributi privati di PTB.

### `FakeTelegram(BaseRequest)` (`tests/scenarios/fake_telegram.py`)
- Registra ogni chiamata come `Call(method, params)` in ordine.
- Simula lo stato minimo di Telegram:
  - `sendMessage`, `sendPoll`: assegna `message_id` crescenti per chat, salva testo, `message_thread_id` e `reply_markup`, e restituisce un `Message` JSON valido (`sendPoll` con un `poll.id`);
  - `editMessageText` / `editMessageReplyMarkup`: aggiorna il messaggio salvato; se testo e markup sono identici risponde `400 Bad Request: message is not modified`, come Telegram;
  - `stopPoll`, `answerCallbackQuery`, `setMessageReaction`, `setMyCommands`, `deleteMessage`: `true` o l'oggetto atteso;
  - `getMe`: il bot di test (con `username`); `getChatAdministrators` / `getChatMember`: dagli admin configurati nel test.
- Un metodo non previsto fa fallire il test con un errore esplicito: nessuna chiamata passa inosservata.
- Helper di lettura: `messages(chat, thread=None)`, `last(chat, thread=None)`, `calls(method)`, `alerts()` (risposte a callback con `show_alert`).

### Orologio (`tests/scenarios/world.py`)
- `monkeypatch.setattr(timeutil, "datetime", FrozenDatetime)`, sottoclasse di `datetime` con `now(tz)` che restituisce l'istante impostato. `World.at("2026-12-01 07:00")` cambia l'istante; anche `AdminCache` riceve un clock legato allo stesso istante.
- Alternativa scartata: `freezegun`, nuova dipendenza per una sola funzione.

### `World`: il DSL dei test
- Fixture `world` (async): DB SQLite in `tmp_path`, `create_all`, `build_application(..., request=FakeTelegram)`, `ctx.http` con `MockTransport` (meteo e Maps configurabili per test), `await app.initialize()`.
- Persone: `ADMIN` (admin del gruppo), `MARIO`, `LUCA`, `GIULIA` (membri), `STRANGER` (mai visto dal bot).
- Azioni, ognuna costruisce il JSON dell'update e chiama `await app.process_update(...)`:
  - `say(user, text, chat="private" | "group", thread=None)` per comandi e testo;
  - `location(user, lat, lon)`, `photo(user, thread, forwarded=False)`;
  - `vote(user, session, options)` (`poll_answer` sul `poll_id` registrato);
  - `click(user, label, on=message)`: trova il pulsante per testo nel `reply_markup` del messaggio e invia la callback con il messaggio vero; per i pulsanti URL (deep link) apre `/start <payload>` in privata.
- Setup ad alto livello, costruiti con le stesse azioni (niente scritture dirette sul DB, salvo dove lo scenario parla di dati preesistenti):
  - `setup_topics()` (`/imposta_topic` nei thread campo, palestra, generale, passaggi);
  - `register(user, ...)` (conversazione `/registrami`);
  - `add_recurring(...)`, `add_extra(...)` (conversazioni admin).
- Job: `run_job(name)` esegue `Job.run(app)` sul job con quel nome; `day(date)` esegue in ordine materializzazione 00:05, apertura 07:00, ping 13:00, chiusura 15:00, chiusura passaggi all'inizio, con orologio allineato.
- `restart()`: nuova `Application` sullo stesso file DB e lo stesso `FakeTelegram`, poi i job di catch-up.

### Collegamento agli scenari
- Decoratore `covers(capability, requirement, scenario)` in `tests/scenarios/coverage.py`: registra la tripla in un set di modulo. Uno stesso test può coprire più scenari.
- `test_spec_coverage`: legge `openspec/specs/**/spec.md` e `openspec/changes/*/specs/**/spec.md` (escluso `archive/`), prende capability dal nome della cartella, `### Requirement:` e `#### Scenario:`, ignora le sezioni `## REMOVED Requirements`, deduplica le triple (stessa capability in più change) e confronta con il registro. pytest importa tutti i moduli in fase di collection, quindi il registro è pieno quando il test gira.
- `EXCLUDED: dict[tripla, motivo]` per gli scenari non riproducibili qui, oggi previsto solo per "Ultimo posto conteso" se la concorrenza vera non è simulabile (il test sequenziale e la PK coprono il vincolo). Il test fallisce anche se un'esclusione non corrisponde più a nessuno scenario.
- `test_fixed_times_match_specs`: `POLL_OPEN_AT == 07:00`, `POLL_PING_AT == 13:00`, `POLL_CLOSE_AT == 15:00`, `BIRTHDAYS_AT == 09:00`, `MATERIALIZE_AT == 00:05`. La fixture degli scenari imposta gli orari delle spec in ogni modulo che li importa (li importano per valore): un orario di prova in `config.py`, come `POLL_OPEN_AT = 16:00`, romperebbe l'ordine della giornata in tutti gli scenari, mentre così si rompe solo questo test.

### Casi trasversali (oltre al singolo scenario)
File `test_day_flows.py`, con l'intera giornata simulata:
- allenamento normale: ricorrenza → 07:00 sondaggio e passaggi → voti, offerta e salite → ping 13:00 → chiusura 15:00 → passaggi chiusi all'inizio → `/classifica` conta i presenti;
- annullato con sondaggio e passaggi aperti: sondaggio chiuso, avviso nel topic campo, messaggio passaggi "annullato" senza pulsanti, offerte cancellate, nessuna presenza conteggiata, `/allenamento` mostra "annullato";
- variato con sondaggio e passaggi aperti: avviso `⚠️ Variazione`, messaggio passaggi con nuovo orario, chiusura dei passaggi al nuovo inizio, `/allenamento` aggiornato;
- correzioni admin: `/presenze` dopo la chiusura cambia la classifica e un voto successivo non la sovrascrive; correzione ad assente toglie dall'auto; `/palestra_correggi` aggiunge e toglie check-in.

### Scenari che falliscono
Un test che fallisce perché il codice non rispetta la spec è un bug: si segna `xfail(strict=True)` con il riferimento al bug e si segnala, senza correggere il codice in questa change e senza ammorbidire l'asserzione. Le correzioni vanno in change separate.

## Risks / Trade-offs

- [Il finto Telegram diverge da quello vero] → Risposte costruite come oggetti PTB (`Message.to_dict()`), errori con i testi reali usati dal codice (`message is not modified`); metodi non previsti fanno fallire il test.
- [Test fragili sul testo italiano] → Le asserzioni cercano parti stabili (orari, nomi, parole chiave dello scenario), non messaggi interi.
- [Suite più lenta] → Una `Application` per test, DB su file in `tmp_path`: atteso sotto i 5 secondi per tutta la suite.
- [Parser delle spec troppo semplice] → Il formato è vincolato da `openspec validate`; il test di copertura ha a sua volta un test su una spec di esempio.

## Migration Plan

Solo test e un parametro facoltativo: nessun deploy, nessuna migrazione.
