# Spec Delta

## Purpose

Collega il bot al gruppo forum della squadra e associa ogni topic (campo, palestra, generale) al ruolo che svolge, così ogni funzione pubblica e ascolta nel posto giusto.

## ADDED Requirements

### Requirement: Gruppo unico configurato
Il sistema SHALL operare solo nel gruppo configurato e nelle chat private. Gli update provenienti da qualsiasi altro gruppo o canale SHALL essere ignorati.

#### Scenario: Bot aggiunto a un altro gruppo
- **WHEN** un utente invia un comando del bot in un gruppo diverso da quello configurato
- **THEN** il sistema non risponde e non registra nulla

### Requirement: Associazione dei topic
Il sistema SHALL permettere a un admin di associare il topic corrente a uno dei ruoli `campo`, `palestra` o `generale`, inviando `/imposta_topic <ruolo>` dentro quel topic. Una nuova associazione per lo stesso ruolo SHALL sostituire la precedente.

#### Scenario: Admin imposta il topic palestra
- **WHEN** un admin invia `/imposta_topic palestra` nel topic "Palestra"
- **THEN** il sistema salva quel topic come topic palestra e conferma nel topic

#### Scenario: Ruolo non valido
- **WHEN** un admin invia `/imposta_topic piscina`
- **THEN** il sistema risponde con l'elenco dei ruoli validi e non salva nulla

#### Scenario: Non admin
- **WHEN** un utente non admin invia `/imposta_topic campo`
- **THEN** il sistema rifiuta il comando

### Requirement: Topic mancante
Se una funzione deve pubblicare in un topic non ancora associato, il sistema SHALL saltare la pubblicazione e registrare un avviso nei log, senza interrompersi.

#### Scenario: Topic campo non configurato all'apertura del sondaggio
- **WHEN** alle 16:00 c'è un allenamento il giorno dopo ma il topic campo non è associato
- **THEN** il sistema non invia il sondaggio e registra un avviso nei log
