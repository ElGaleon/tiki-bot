# Spec Delta

## ADDED Requirements

### Requirement: Accesso al gruppo dopo la registrazione
Quando un utente chiede di entrare nel gruppo configurato, il sistema SHALL approvare subito la richiesta se l'utente è registrato. Altrimenti SHALL scrivergli in privato con un bottone per registrarsi e SHALL lasciare la richiesta in sospeso. Quando un utente completa la registrazione, il sistema SHALL approvare la sua richiesta in sospeso, se esiste.

#### Scenario: Richiesta di un utente non registrato
- **WHEN** un utente non registrato chiede di entrare nel gruppo
- **THEN** il sistema gli scrive in privato con il bottone per registrarsi e non approva la richiesta

#### Scenario: Registrazione completata
- **WHEN** quell'utente completa `/registrami`
- **THEN** il sistema approva la richiesta e glielo conferma

#### Scenario: Utente già registrato
- **WHEN** un utente registrato chiede di entrare nel gruppo
- **THEN** il sistema approva subito la richiesta

#### Scenario: Registrazione senza richiesta
- **WHEN** un utente che non ha chiesto di entrare completa `/registrami`
- **THEN** il sistema conferma la registrazione come sempre
