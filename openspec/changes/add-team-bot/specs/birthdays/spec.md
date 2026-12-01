# Spec Delta

## Purpose

Fa gli auguri ai giocatori nel giorno del loro compleanno, usando la data di nascita registrata.

## ADDED Requirements

### Requirement: Auguri automatici
Il sistema SHALL pubblicare alle 09:00 Europe/Rome, nel topic generale, un messaggio di auguri che menziona ogni giocatore che compie gli anni quel giorno.

#### Scenario: Un compleanno
- **WHEN** oggi è il 15/03 e Mario Rossi è nato il 15/03/1998
- **THEN** alle 09:00 il topic generale riceve gli auguri con la menzione di Mario

#### Scenario: Nessun compleanno
- **WHEN** oggi nessun giocatore compie gli anni
- **THEN** il sistema non pubblica nulla

### Requirement: Nati il 29 febbraio
Negli anni non bisestili il sistema SHALL fare gli auguri ai nati il 29/02 il 28/02.

#### Scenario: Anno non bisestile
- **WHEN** è il 28/02/2027 e un giocatore è nato il 29/02/2000
- **THEN** il sistema gli fa gli auguri
