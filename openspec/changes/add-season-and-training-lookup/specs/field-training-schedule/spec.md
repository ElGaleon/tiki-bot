# Spec Delta

## ADDED Requirements

### Requirement: Stagione
Il sistema SHALL permettere a un admin, in chat privata, di impostare la stagione con `/stagione GG/MM/AAAA GG/MM/AAAA` (inizio e fine, inclusi). Esiste al massimo una stagione; un nuovo comando SHALL sostituire la precedente. La fine SHALL essere uguale o successiva all'inizio. `/stagione` senza argomenti SHALL mostrare la stagione attuale o dire che non è impostata.

#### Scenario: Impostazione della stagione
- **WHEN** un admin invia `/stagione 01/09/2026 30/06/2027`
- **THEN** il sistema salva la stagione e conferma le due date

#### Scenario: Date invertite
- **WHEN** un admin invia `/stagione 30/06/2027 01/09/2026`
- **THEN** il sistema rifiuta il comando e non cambia la stagione

#### Scenario: Non admin
- **WHEN** un utente non admin invia `/stagione 01/09/2026 30/06/2027`
- **THEN** il sistema rifiuta il comando

#### Scenario: Consultazione
- **WHEN** un admin invia `/stagione` senza argomenti con una stagione impostata
- **THEN** il sistema risponde con le date di inizio e fine

### Requirement: Ricorrenze limitate alla stagione
Con una stagione impostata, il sistema SHALL pianificare gli allenamenti ricorrenti solo nelle date dentro la stagione. Quando la stagione viene impostata o cambiata, il sistema SHALL rimuovere gli allenamenti ricorrenti già pianificati fuori dalle nuove date che non hanno ancora un sondaggio. Gli allenamenti extra SHALL restare possibili in qualsiasi data. Senza stagione impostata, le ricorrenze SHALL essere pianificate senza limiti di date.

#### Scenario: Fine stagione
- **WHEN** la stagione finisce il 30/06/2027 e c'è una ricorrenza il martedì
- **THEN** il sistema non pianifica allenamenti nei martedì dopo il 30/06/2027

#### Scenario: Stagione accorciata
- **WHEN** un admin anticipa la fine della stagione a una data prima di un allenamento ricorrente già pianificato e senza sondaggio
- **THEN** quell'allenamento viene rimosso dal calendario

#### Scenario: Allenamento con sondaggio già inviato
- **WHEN** un admin cambia la stagione escludendo oggi, e l'allenamento di oggi ha già il sondaggio
- **THEN** l'allenamento di oggi resta in calendario

#### Scenario: Inizio stagione
- **WHEN** la stagione inizia il 01/09/2026 e oggi è il 25/08/2026
- **THEN** il sistema pianifica le ricorrenze solo a partire dal 01/09/2026

#### Scenario: Extra fuori stagione
- **WHEN** un admin crea un allenamento extra il 15/07/2027, dopo la fine della stagione
- **THEN** il sistema crea l'allenamento

### Requirement: Posizione da link Google Maps
Nel passo della posizione di un allenamento, il sistema SHALL accettare, oltre alla posizione condivisa da Telegram, a `lat,lon` e a `-` per saltare, un link di Google Maps lungo o corto (`maps.app.goo.gl`, `goo.gl/maps`) da cui ricava le coordinate. Se dal link non si ricavano coordinate valide, il sistema SHALL spiegarlo e chiedere di nuovo la posizione.

#### Scenario: Link lungo
- **WHEN** un admin incolla `https://www.google.com/maps/place/Parco+Nord/@45.5279,9.2019,17z`
- **THEN** il sistema salva le coordinate 45.5279, 9.2019

#### Scenario: Link corto
- **WHEN** un admin incolla un link `https://maps.app.goo.gl/...` che porta a un luogo
- **THEN** il sistema segue il link, ricava le coordinate del luogo e le salva

#### Scenario: Link senza coordinate
- **WHEN** un admin incolla un link di Google Maps da cui non si ricavano coordinate, oppure un link di un altro sito
- **THEN** il sistema spiega che non riesce a leggere la posizione e la chiede di nuovo

#### Scenario: Link corto non raggiungibile
- **WHEN** Google non risponde entro 5 secondi a un link corto
- **THEN** il sistema spiega che non riesce a leggere il link e chiede di nuovo la posizione
