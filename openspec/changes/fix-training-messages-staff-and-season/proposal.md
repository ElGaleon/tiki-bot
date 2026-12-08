# Proposal

## Why

La classifica serve per le premiazioni mensili, ma dopo una correzione di presenza può mostrare percentuali sopra il 100%: così non è credibile. I giocatori ricevono le informazioni dell'allenamento in formati diversi (sondaggio, `/allenamento`, `/meteo`, variazioni) e si perdono orario, luogo o meteo. Coach e staff votano come i giocatori e finiscono nelle statistiche. Infine, per la nuova stagione il conteggio delle presenze deve partire e finire alle date della stagione, che oggi non contano per le statistiche.

## What Changes

- Un solo formato per ogni messaggio su un allenamento: titolo, poi orario, luogo (link Google Maps se ha coordinate) e meteo, ognuno su una riga. Lo usano il messaggio del sondaggio, `/allenamento`, `/meteo` e l'avviso di variazione. `/allenamento` mostra ora anche il meteo.
- La registrazione ha un ultimo passo: "Fai parte dello staff?" con due pulsanti. Il coach risponde sì ed è staff. Gli admin del gruppo non diventano staff da soli, perché tra loro ci sono i capitani, che giocano. Gli admin possono cambiare il flag staff da `/giocatori`.
- Lo staff può votare il sondaggio, ma non entra nelle statistiche di campo e palestra (classifica, `/stats`, riepilogo mensile, premiazione, sito) e non riceve il ping delle 13:00.
- Nuovo comando privato `/sondaggio` per staff e admin: mostra presenti, assenti e chi non ha votato nei sondaggi aperti, prima della chiusura.
- **BREAKING** (statistiche): il denominatore della percentuale campo è lo stesso per tutti, cioè gli allenamenti tenuti nel periodo, senza partire dalla data di registrazione del giocatore. Lo stesso vale per le settimane dell'obiettivo palestra. Nessuna percentuale supera il 100%.
- Le date della stagione delimitano anche il conteggio: le statistiche considerano solo i giorni dentro la stagione impostata.
- `/stagione` accetta le date anche in formato `GG/MM/AA`, spiega quale data è sbagliata e conferma da quando a quando si contano le presenze. `/stats` accetta gli stessi formati.

## Capabilities

### New Capabilities
- Nessuna.

### Modified Capabilities
- `field-attendance`: formato unico del messaggio informativo, risultati del sondaggio per lo staff, staff escluso dal ping.
- `training-lookup`: `/allenamento` e `/meteo` usano il formato unico, con meteo.
- `team-roster`: passo staff nella registrazione, flag staff modificabile dagli admin.
- `attendance-stats`: denominatore uguale per tutti, conteggio limitato alla stagione, staff escluso.
- `gym-attendance`: settimane dell'obiettivo uguali per tutti, staff escluso.
- `field-training-schedule`: inserimento delle date di stagione e stagione come periodo di conteggio.

## Impact

- DB: colonna `staff` su `players` con migrazione Alembic (default falso).
- Codice: `features/field_attendance/`, `features/schedule/`, `features/weather/`, `features/roster/`, `features/stats/`, `dashboard/data.py`, `app.py` (menu comandi), un formattatore condiviso in `core/`.
- Fuori scope: ruoli diversi dentro lo staff, risultati del sondaggio nel gruppo, storico delle stagioni passate.
