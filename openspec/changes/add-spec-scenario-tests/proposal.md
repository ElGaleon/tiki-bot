# Proposal

## Why

I test attuali coprono bene i service, ma quasi mai il percorso reale di un update Telegram: handler, filtri, conversazioni, callback, job e il modo in cui le feature si chiamano tra loro. Due bug arrivati in produzione lo mostrano: i pulsanti del carpool (`cp:j:<id>`) rompevano `callback_ints`, e il DB non migrato. Per provare un caso bisognava cambiare gli orari in `config.py` (oggi `POLL_OPEN_AT` è alle 16:00 per prova) e usare il gruppo vero della squadra.

Le spec OpenSpec descrivono già tutti i casi (circa 130 scenari in 12 capability). Ogni scenario dovrebbe diventare un test eseguito sull'applicazione vera, con orologio controllato e Telegram simulato.

## What Changes

- Nuovo harness di test che avvia la vera `Application` di python-telegram-bot con un livello HTTP finto: registra ogni chiamata alla Bot API e risponde come Telegram, senza rete.
- Orologio controllabile (Europe/Rome) e job lanciati a comando: si simula una giornata intera (00:05, 07:00, 13:00, 15:00, inizio allenamento) in pochi millisecondi.
- Un test per ogni scenario delle spec, raggruppati per capability, che seguono i casi reali: allenamento normale, annullato con sondaggio e passaggi aperti, variato con sondaggio e passaggi aperti, correzioni admin di presenze e palestra, carpool, stagione, `/allenamento`, compleanni, paste, classifica, riavvii.
- Un test di copertura che legge le spec in `openspec/specs/` e `openspec/changes/*/specs/` e fallisce se uno scenario non ha un test collegato. Le poche eccezioni sono elencate con il motivo.
- Una sola modifica al codice di produzione: `build_application` accetta un `request` facoltativo, per iniettare il livello HTTP finto. In produzione resta `None` e il comportamento non cambia.

## Capabilities

### New Capabilities
- Nessuna: la change non cambia il comportamento del bot (`skip_specs: true`).

### Modified Capabilities
- Nessuna.

## Impact

- Nuovi file in `tests/scenarios/`; nessuna nuova dipendenza.
- `src/ultimate_bot/app.py`: parametro `request` facoltativo in `build_application`.
- Gli scenari che falliscono sono bug reali: vanno segnalati e corretti in una change dedicata, non nascosti indebolendo il test.
- Con `POLL_OPEN_AT = 16:00` il test che confronta gli orari fissi con le spec fallisce di proposito finché non si torna alle 07:00.
- Fuori scope: comandi di debug sul bot (punto 2 discusso), gruppo Telegram di test (punto 3), test contro la vera Bot API.
