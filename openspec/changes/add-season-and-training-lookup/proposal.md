# Proposal

## Why

Oggi nessuno può chiedere al bot se c'è allenamento in un certo giorno: bisogna aspettare il sondaggio delle 07:00 o chiedere ai coach. Inoltre gli allenamenti ricorrenti continuano all'infinito, anche d'estate o durante la pausa, e gli admin devono annullarli uno per uno. Infine, per dare la posizione del campo serve condividerla da Telegram o scrivere le coordinate: chi organizza ha quasi sempre già un link di Google Maps.

## What Changes

- Nuovo comando `/allenamento`, per tutti, nel gruppo e in privata. Accetta solo `oggi`, `domani`, `GG/MM/AA` e `GG/MM/AAAA`. Risponde con orario, luogo, link a Google Maps e stato (annullato), oppure "Nessun allenamento". Con qualsiasi altro argomento risponde con l'elenco dei quattro formati accettati.
- Nuovo comando admin `/stagione GG/MM/AAAA GG/MM/AAAA` in chat privata: imposta la data di inizio e di fine della stagione. C'è una sola stagione attiva; un nuovo comando la sostituisce. `/stagione` senza argomenti mostra quella attuale.
- Gli allenamenti ricorrenti vengono pianificati solo dentro la stagione. Quando la stagione cambia, gli allenamenti ricorrenti già pianificati fuori dalle nuove date e senza sondaggio vengono rimossi.
- Gli allenamenti extra restano possibili in qualsiasi data, anche fuori stagione.
- Senza stagione impostata il comportamento resta quello di oggi.
- Nel passo "posizione" di `/ricorrenti`, `/allenamento_extra` e `/modifica_allenamento` si può incollare un link di Google Maps, lungo o corto (`maps.app.goo.gl`). Condivisione della posizione, `lat,lon` e `-` continuano a funzionare.

## Capabilities

### New Capabilities
- `training-lookup`: consultazione degli allenamenti di un giorno con `/allenamento`.

### Modified Capabilities
- `field-training-schedule`: aggiunti i requisiti su stagione e posizione da link Google Maps (solo requisiti nuovi, nessun requisito esistente cambia testo).

## Impact

- Codice: `features/schedule/` (stagione, materializzazione, parsing link, `/stagione`, `/allenamento`), `app.py` (menu comandi).
- DB: nuova tabella `seasons` con una migrazione Alembic.
- Rete: richiesta HTTP verso Google solo per risolvere i link corti, con il client `httpx` esistente e timeout di 5 secondi. Nessuna nuova dipendenza.
- Dipende da `add-team-bot` (calendario e posizione esistenti).
- Fuori scope: più stagioni o pause dentro la stagione, ricerca del luogo per nome, `/allenamento` su intervalli di date, meteo nella risposta.
