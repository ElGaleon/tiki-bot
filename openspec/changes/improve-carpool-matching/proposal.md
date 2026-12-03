# Proposal

## Why

Il messaggio dell'allenamento mette orario e luogo sulla stessa riga e si legge male. Nei passaggi manca metà dell'incontro: chi guida offre posti, ma chi cerca un passaggio non ha modo di dirlo, e chi sale non sa se al ritorno il guidatore si ferma per la doccia.

## What Changes

- Il messaggio informativo del campo mostra un'informazione per riga: orario e luogo su righe diverse.
- Il luogo nel messaggio informativo è un link a Google Maps quando ha coordinate, come in `/allenamento`.
- L'offerta di passaggio chiede anche se il guidatore fa la doccia dopo l'allenamento (due pulsanti, dopo i posti). Il messaggio passaggi lo mostra per ogni auto.
- Nuovo pulsante "🙏 Cerco passaggio": in privato il giocatore scrive da dove parte. Il messaggio passaggi elenca chi cerca e da dove, così i guidatori vedono a chi dare un passaggio.
- La richiesta sparisce quando il giocatore sale in un'auto, offre un passaggio, risulta assente, la ritira o l'allenamento viene annullato.
- Il pulsante "❌ Ritiro offerta" diventa "❌ Ritiro offerta o richiesta" e ritira l'una o l'altra.

## Capabilities

### New Capabilities
- Nessuna.

### Modified Capabilities
- `field-carpool`: doccia nell'offerta, richieste di passaggio, ritiro esteso alle richieste.
- `field-attendance`: formato del messaggio informativo.

## Impact

- DB: colonna `shower_after` su `carpool_offers` e tabella `carpool_requests`, con una migrazione Alembic.
- Codice: `features/carpool/` (service, handlers, jobs), `features/field_attendance/jobs.py`.
- Fuori scope: abbinamento automatico richiesta-auto, notifiche private ai guidatori, passaggi per il ritorno separati dall'andata.
