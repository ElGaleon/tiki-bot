# Proposal

## Why

Troppi giocatori non rispondono al sondaggio di presenza, e il coach non sa chi aspettarsi in campo. Serve una regola che responsabilizzi chi non vota entro le 15:00.

## What Changes

- Ogni giocatore non staff ha un contatore di mancate risposte da 0 a 3. Alla chiusura del sondaggio (15:00) chi non ha risposto sale di 1.
- Al terzo strike il giocatore entra nella lista paste con motivo "sondaggio" e il contatore torna a 0.
- Alla chiusura il bot pubblica nel topic campo un solo messaggio con i non votanti e il loro contatore (es. 2/3), segnalando chi finisce nella lista paste.
- Se dopo la chiusura un admin segna presente un giocatore che non aveva risposto, il giocatore è aggiunto ai responsabili materiale come extra, oltre ai 4 scelti, senza sostituire nessuno. Il bot lo annuncia nel topic campo.
- Gli extra restano anche dopo `/responsabili`, contano nello storico turni e non spariscono se la presenza viene tolta. Lo strike già dato non viene annullato.
- Nessuno strike per allenamenti annullati.

## Capabilities

### New Capabilities
- Nessuna.

### Modified Capabilities
- `field-attendance`: strike per chi non vota entro la chiusura, messaggio di chiusura.
- `pastry-duty`: ingresso automatico al terzo strike.
- `equipment-duty`: responsabili extra aggiunti dagli admin dopo la chiusura.

## Impact

- Codice: `features/field_attendance/{jobs,service,handlers}.py`, `features/equipment/service.py`, `features/pastry/service.py`, `db/models.py`; test scenario con Telegram simulato.
- Migrazione Alembic: `players.missed_votes` (default 0) e `equipment_duties.extra` (default false).
- Nessuna variabile d'ambiente: il limite 3 è una costante in `config.py`.
