# Spec Delta

## MODIFIED Requirements

### Requirement: Associazione dei topic
Il sistema SHALL permettere a un admin di associare il topic corrente a uno dei ruoli `campo`, `palestra`, `generale` o `passaggi`, inviando `/imposta_topic <ruolo>` dentro quel topic. Una nuova associazione per lo stesso ruolo SHALL sostituire la precedente.

#### Scenario: Admin imposta il topic palestra
- **WHEN** un admin invia `/imposta_topic palestra` nel topic "Palestra"
- **THEN** il sistema salva quel topic come topic palestra e conferma nel topic

#### Scenario: Admin imposta il topic passaggi
- **WHEN** un admin invia `/imposta_topic passaggi` nel topic "Passaggi"
- **THEN** il sistema salva quel topic come topic passaggi e conferma nel topic

#### Scenario: Ruolo non valido
- **WHEN** un admin invia `/imposta_topic piscina`
- **THEN** il sistema risponde con l'elenco dei ruoli validi e non salva nulla

#### Scenario: Non admin
- **WHEN** un utente non admin invia `/imposta_topic campo`
- **THEN** il sistema rifiuta il comando
