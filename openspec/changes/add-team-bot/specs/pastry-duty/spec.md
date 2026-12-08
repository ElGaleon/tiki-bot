# Spec Delta

## Purpose

Tiene la lista di chi deve portare le paste, per compleanno o per penitenza decisa da coach e capitani, e lo ricorda a ogni allenamento in campo.

## ADDED Requirements

### Requirement: Ingresso automatico per compleanno
Il sistema SHALL aggiungere alla lista paste, con motivo "compleanno", ogni giocatore nel giorno in cui riceve gli auguri.

#### Scenario: Compleanno
- **WHEN** il sistema fa gli auguri a un giocatore
- **THEN** il giocatore compare nella lista paste con motivo "compleanno"

### Requirement: Gestione manuale da admin
Il sistema SHALL permettere agli admin, in chat privata, di aggiungere un giocatore alla lista con un motivo libero (`/paste_aggiungi`) e di segnare come saldata una voce della lista (`/paste_fatto`). Le voci saldate SHALL sparire dalla lista.

#### Scenario: Penitenza
- **WHEN** un admin aggiunge un giocatore con motivo "ritardo"
- **THEN** il giocatore compare nella lista paste con motivo "ritardo"

#### Scenario: Paste portate
- **WHEN** un admin segna come saldata la voce di un giocatore
- **THEN** quella voce non compare più nella lista

### Requirement: Consultazione e promemoria
Il sistema SHALL mostrare la lista paste aperta a chiunque usi `/paste`. SHALL anche includerla nel messaggio informativo di ogni sondaggio campo, quando non è vuota.

#### Scenario: Promemoria all'allenamento
- **WHEN** alle 16:00 del giorno prima parte il sondaggio campo e la lista contiene due giocatori
- **THEN** il messaggio informativo ricorda a entrambi di portare le paste

#### Scenario: Lista vuota
- **WHEN** la lista paste è vuota al momento del sondaggio
- **THEN** il messaggio informativo non contiene la sezione paste
