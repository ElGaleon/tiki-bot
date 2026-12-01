# Proposal

## Why

Oggi un allenamento ha solo l'orario di inizio. I giocatori non sanno quando finisce, e quindi non sanno organizzare il ritorno, i passaggi o gli impegni dopo. Gli admin vogliono indicarlo quando creano o modificano un allenamento.

## What Changes

- Ogni allenamento ha un orario di fine, inserito come intervallo nello stesso messaggio di oggi:
  - `/ricorrenti`: `mar 20:00-22:00 Parco Nord`
  - `/allenamento_extra`: `28/11/2026 20:00-22:00 Parco Nord`
  - `/modifica_allenamento`: `21:00-23:00` oppure `21:00-23:00 Palazzetto`
- **BREAKING (per gli admin):** l'orario di fine è obbligatorio. I formati con il solo inizio (`mar 20:00 Parco Nord`, `21:00`) vengono rifiutati con un messaggio che mostra il nuovo formato.
- La fine deve essere dopo l'inizio, nello stesso giorno: niente allenamenti oltre la mezzanotte.
- Gli allenamenti ricorrenti e le sessioni già salvati restano senza orario di fine e vengono mostrati con il solo inizio, finché un admin non li modifica.
- La modifica di una ricorrenza aggiorna anche la fine delle sessioni future non modificate a mano, come oggi per l'inizio.
- L'intervallo `20:00–22:00` compare nel messaggio e nella domanda del sondaggio campo, in `/allenamento`, nel messaggio passaggi e nelle liste degli admin.

## Capabilities

### New Capabilities
- Nessuna.

### Modified Capabilities
- `field-training-schedule`: aggiunti i requisiti su inserimento e visualizzazione dell'orario di fine (solo requisiti nuovi, nessun testo esistente cambia).

## Impact

- DB: colonna `end_time` nullable su `recurring_trainings` e `training_sessions`, con una migrazione Alembic.
- Codice: `core/timeutil.py` (parsing e formato intervallo), `features/schedule/` (parser, service, handler, `/allenamento`), `features/field_attendance/jobs.py` e `handlers.py` (sondaggio e liste), `features/carpool/jobs.py` (intestazione).
- Nessuna nuova dipendenza.
- Invariati: apertura del sondaggio, chiusura dei passaggi all'inizio e meteo all'orario di inizio.
- Fuori scope: allenamenti oltre la mezzanotte, durata predefinita, compilazione automatica della fine per i dati esistenti.
