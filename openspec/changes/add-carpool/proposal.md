# Proposal

## Why

Per andare al campo molti giocatori si organizzano in auto, oggi con messaggi sparsi nel gruppo che si perdono. Un messaggio unico per allenamento, gestito dal bot, mostra chi guida, quanti posti restano e chi è già a bordo, ed è sempre aggiornato. Il gruppo ha già un topic "Passaggi" dedicato.

## What Changes

- Nuovo ruolo di topic `passaggi`, associabile con `/imposta_topic passaggi`.
- Ogni giorno con allenamento, alle 07:00, il bot pubblica nel topic passaggi un messaggio con tastiera inline per quella sessione.
- Un giocatore offre un passaggio dal pulsante del messaggio: il bot gli scrive in privata per chiedere i posti (1-8), il punto di partenza e l'orario di partenza, tutti obbligatori. L'orario deve essere valido e precedente all'inizio dell'allenamento.
- Nel messaggio le auto sono ordinate per orario di partenza.
- Gli altri giocatori salgono o scendono da un'auto con un pulsante (toggle). Un giocatore sta in una sola auto per sessione. Un'auto piena rifiuta nuovi passeggeri.
- Il guidatore può ritirare l'offerta: i passeggeri vengono avvisati con una menzione.
- Un passeggero che vota Assente nel sondaggio del campo viene tolto in automatico dalla sua auto. Un guidatore che vota Assente perde l'offerta, come se l'avesse ritirata.
- Se l'allenamento viene annullato, le offerte vengono cancellate e il messaggio lo segnala.
- Il messaggio accetta modifiche fino all'orario di inizio dell'allenamento, poi i pulsanti spariscono.

## Capabilities

### New Capabilities
- `field-carpool`: offerte di passaggio per gli allenamenti in campo, posti, passeggeri, ritiro, effetti di assenza e annullamento.

### Modified Capabilities
- `group-topics`: il requisito "Associazione dei topic" accetta anche il ruolo `passaggi`.

## Impact

- Nuovo modulo `src/ultimate_bot/features/carpool/` (handlers, service, register).
- DB: nuove tabelle `carpool_offers` e `carpool_rides`, colonna `training_sessions.carpool_message_id`. Una migrazione Alembic.
- Integrazioni con feature esistenti: job delle 07:00 e catch-up all'avvio (field-attendance), annullamento sessione (field-training-schedule), risposta Assente al sondaggio (field-attendance), ruoli topic (group-topics).
- Nessuna nuova dipendenza.
- Dipende da `add-team-bot`: va implementata e archiviata dopo.
- Fuori scope: mappe e percorsi, viaggio di ritorno, rimborso carburante, passaggi per tornei ed eventi.
