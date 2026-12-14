# Spec Delta

## ADDED Requirements

### Requirement: Responsabili extra da correzione admin
Se dopo la chiusura del sondaggio un admin segna presente un giocatore non staff che non aveva alcuna risposta, il sistema SHALL aggiungerlo ai responsabili materiale di quell'allenamento come extra, anche oltre i 4 scelti, senza sostituire nessuno, e SHALL annunciarlo nel topic campo in risposta al sondaggio. Se il giocatore aveva già una risposta, o è staff, il sistema SHALL non aggiungerlo. Lo strike già assegnato SHALL restare.

#### Scenario: Aggiunta dopo la chiusura
- **WHEN** alle 15:10 un admin segna presente un giocatore senza risposta, con 4 responsabili già scelti
- **THEN** i responsabili diventano 5 e il bot annuncia l'aggiunta nel topic campo

#### Scenario: Giocatore che aveva votato assente
- **WHEN** dopo la chiusura un admin segna presente un giocatore che aveva votato "Assente"
- **THEN** il giocatore non diventa responsabile

#### Scenario: Correzione prima della chiusura
- **WHEN** un admin segna presente un giocatore senza risposta prima delle 15:00
- **THEN** il giocatore non è extra e può essere scelto o no come gli altri presenti

### Requirement: Persistenza dei responsabili extra
Un responsabile extra SHALL restare responsabile anche se un admin toglie poi la presenza. Il ricalcolo `/responsabili` SHALL conservare gli extra e SHALL scegliere gli altri responsabili tra i presenti che non sono extra. Gli extra SHALL contare come turni nello storico.

#### Scenario: Presenza tolta poi
- **WHEN** un admin toglie la presenza a un responsabile extra
- **THEN** il giocatore resta responsabile

#### Scenario: Ricalcolo
- **WHEN** un admin lancia `/responsabili` dopo l'aggiunta di un extra
- **THEN** la nuova scelta dei responsabili include ancora l'extra, in più dei responsabili ripescati
