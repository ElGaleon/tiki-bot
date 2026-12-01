# Proposal

## Why

- La scheda palestra oggi gira come file nei messaggi e si perde nello storico. I giocatori vogliono ritrovarla con un comando, e i coach vogliono aggiornarla senza ripostarla a mano.
- Chi porta il materiale al campo (dischi, coni, pettorine) viene deciso a voce, e finisce sempre sulle stesse persone. Serve una scelta automatica ed equa tra i presenti.

## What Changes

- `/scheda` (ovunque, tutti): il bot invia l'ultima scheda palestra caricata (PDF o XLSX).
- `/scheda_aggiungi` (privata, admin): il bot chiede il file; un PDF o XLSX diventa la scheda corrente. Altri formati vengono rifiutati.
- Alla chiusura del sondaggio campo (15:00) il bot sceglie fino a 4 responsabili materiale tra i presenti e li menziona nel topic campo:
  1. pool: i 4 presenti con meno presenze al campo negli ultimi 28 giorni, più chi è a pari merito con il quarto;
  2. nel pool, chi ha fatto meno volte il responsabile ha la precedenza; a parità si sorteggia;
  3. se il gruppo con meno turni non basta ad arrivare a 4, si completa con il gruppo successivo, sempre a sorteggio.
- Le scelte sono salvate e contano per i turni futuri.

## Capabilities

### New Capabilities
- `gym-plan`: caricamento e consultazione della scheda palestra.
- `equipment-duty`: scelta dei responsabili materiale alla chiusura del sondaggio.

### Modified Capabilities
- Nessuna.

## Impact

- DB: tabelle `gym_plans` e `equipment_duties`, una migrazione Alembic.
- Codice: nuova feature `features/gym_plan/`, nuovo `features/equipment/service.py`, chiamata da `field_attendance/jobs.py::close_poll`; menu comandi in `app.py`; README.
- Nessuna nuova dipendenza.
- Fuori scope: più schede contemporanee, notifica nel topic palestra al caricamento, scambio manuale dei responsabili da parte degli admin.
