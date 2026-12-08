# Spec Delta

## MODIFIED Requirements

### Requirement: Stagione
Il sistema SHALL permettere a un admin, in chat privata, di impostare la stagione con `/stagione <inizio> <fine>` (inclusi), con date in formato `GG/MM/AA` o `GG/MM/AAAA`. Esiste al massimo una stagione; un nuovo comando SHALL sostituire la precedente. La fine SHALL essere uguale o successiva all'inizio. Le date della stagione SHALL delimitare sia la pianificazione delle ricorrenze sia il conteggio delle presenze. `/stagione` senza argomenti SHALL mostrare la stagione attuale o dire che non è impostata, con il formato d'uso.

#### Scenario: Impostazione della stagione
- **WHEN** un admin invia `/stagione 01/09/2026 30/06/2027`
- **THEN** il sistema salva la stagione e conferma le due date e che le presenze si contano dal 01/09/2026 al 30/06/2027

#### Scenario: Anno a due cifre
- **WHEN** un admin invia `/stagione 01/09/26 30/06/27`
- **THEN** il sistema salva la stagione dal 01/09/2026 al 30/06/2027

#### Scenario: Data non valida
- **WHEN** un admin invia `/stagione 31/02/2027 30/06/2027`
- **THEN** il sistema indica che la data di inizio non è valida, mostra il formato d'uso e non cambia la stagione

#### Scenario: Numero di date sbagliato
- **WHEN** un admin invia `/stagione 01/09/2026`
- **THEN** il sistema risponde con il formato d'uso e non cambia la stagione

#### Scenario: Date invertite
- **WHEN** un admin invia `/stagione 30/06/2027 01/09/2026`
- **THEN** il sistema rifiuta il comando e non cambia la stagione

#### Scenario: Non admin
- **WHEN** un utente non admin invia `/stagione 01/09/2026 30/06/2027`
- **THEN** il sistema rifiuta il comando

#### Scenario: Consultazione
- **WHEN** un admin invia `/stagione` senza argomenti con una stagione impostata
- **THEN** il sistema risponde con le date di inizio e fine
