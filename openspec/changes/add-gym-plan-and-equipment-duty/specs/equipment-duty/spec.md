# Spec Delta

## ADDED Requirements

### Requirement: Scelta dei responsabili materiale
Alla chiusura del sondaggio di un allenamento non annullato, il sistema SHALL scegliere fino a 4 responsabili materiale tra i giocatori presenti e SHALL menzionarli in un messaggio nel topic campo, in risposta al sondaggio. La scelta SHALL avvenire così:
1. il pool contiene i 4 presenti con meno presenze al campo negli ultimi 28 giorni, più chi ha le stesse presenze del quarto;
2. nel pool hanno la precedenza i giocatori che sono stati responsabili meno volte;
3. tra giocatori con lo stesso numero di turni il sistema SHALL sorteggiare;
4. se i giocatori con meno turni sono meno di quelli che mancano, il sistema SHALL prenderli tutti e completare con il gruppo successivo, con lo stesso criterio.
Se i presenti sono meno di 4, sono tutti responsabili. Senza presenti il sistema SHALL non inviare nulla. La scelta SHALL essere salvata e SHALL avvenire una sola volta per allenamento, anche dopo un riavvio.

#### Scenario: Pochi presenti
- **WHEN** alle 15:00 il sondaggio si chiude con 3 presenti
- **THEN** il sistema menziona tutti e 3 come responsabili materiale

#### Scenario: Meno presenti al campo
- **WHEN** alle 15:00 ci sono 5 presenti e uno di loro ha più presenze degli altri quattro nelle ultime 4 settimane
- **THEN** i responsabili sono gli altri quattro

#### Scenario: Precedenza a chi ha fatto meno turni
- **WHEN** nel pool ci sono 5 giocatori, 3 mai responsabili, 1 responsabile una volta e 1 responsabile due volte
- **THEN** i responsabili sono i 3 mai responsabili e quello con un turno

#### Scenario: Nessun presente
- **WHEN** alle 15:00 il sondaggio si chiude senza presenti
- **THEN** il sistema non sceglie responsabili e non invia messaggi

#### Scenario: Riavvio dopo la chiusura
- **WHEN** il bot si riavvia dopo che i responsabili di oggi sono già stati scelti
- **THEN** il sistema non sceglie di nuovo e non invia un secondo messaggio
