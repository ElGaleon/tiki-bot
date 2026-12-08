# Spec Delta

## Purpose

Raccoglie le presenze agli allenamenti in campo con un sondaggio Telegram giornaliero, ricorda di votare a chi non l'ha fatto e permette a coach e capitani di correggere le presenze.

## ADDED Requirements

### Requirement: Apertura del sondaggio il giorno prima
Il sistema SHALL inviare alle 16:00 Europe/Rome del giorno prima, nel topic campo, un messaggio informativo e un sondaggio nativo non anonimo per ogni allenamento non annullato del giorno dopo. Il sondaggio resta aperto fino alle 15:00 del giorno dell'allenamento. Il messaggio informativo contiene "Allenamento di domani", orario, luogo, meteo, lista paste e "Vota entro domani alle 15:00". Il sondaggio ha le opzioni "✅ Presente" e "❌ Assente". Un allenamento creato o riattivato quando la sua finestra è già aperta SHALL ricevere il sondaggio subito.

#### Scenario: Giorno con allenamento
- **WHEN** sono le 16:00 di un mercoledì e giovedì c'è allenamento alle 20:00
- **THEN** il topic campo riceve il messaggio informativo dell'allenamento di domani e il sondaggio

#### Scenario: Giorno senza allenamento
- **WHEN** sono le 16:00 e il giorno dopo non ci sono allenamenti
- **THEN** il sistema non invia nulla nel topic campo

#### Scenario: Riavvio durante la finestra
- **WHEN** il bot si riavvia alle 09:00 e il sondaggio di oggi non è mai stato inviato
- **THEN** il sistema lo invia all'avvio

#### Scenario: Riavvio dopo le 16:00
- **WHEN** il bot si riavvia alle 17:00 e il sondaggio dell'allenamento di domani non è mai stato inviato
- **THEN** il sistema lo invia all'avvio

#### Scenario: Allenamento extra per domani
- **WHEN** alle 18:00 un admin crea un allenamento extra per domani
- **THEN** il sistema invia subito il messaggio informativo e il sondaggio

### Requirement: Conteggio delle risposte
Il sistema SHALL registrare la presenza o l'assenza di un giocatore a ogni sua risposta al sondaggio, finché il sondaggio è aperto. Se il giocatore ritira il voto, il sistema SHALL considerarlo senza risposta.

#### Scenario: Cambio di risposta
- **WHEN** un giocatore vota "Presente" e poi cambia in "Assente" prima delle 15:00
- **THEN** il sistema registra il giocatore come assente

#### Scenario: Voto ritirato
- **WHEN** un giocatore ritira il proprio voto
- **THEN** il sistema non conta il giocatore come presente

### Requirement: Correzioni degli admin prevalgono
Una presenza impostata da un admin SHALL prevalere su qualsiasi risposta al sondaggio dello stesso giocatore per lo stesso allenamento, anche se successiva.

#### Scenario: Voto dopo una correzione
- **WHEN** un admin segna un giocatore presente e il giocatore poi vota "Assente" prima delle 15:00
- **THEN** il giocatore resta presente

### Requirement: Ping ai non votanti alle 13:00
Il sistema SHALL inviare alle 13:00, nel topic campo, un unico messaggio che menziona i giocatori registrati che non hanno ancora risposto al sondaggio aperto.

#### Scenario: Alcuni non hanno votato
- **WHEN** alle 13:00 due giocatori registrati non hanno votato
- **THEN** il sistema pubblica un messaggio che menziona entrambi

#### Scenario: Tutti hanno votato
- **WHEN** alle 13:00 tutti i giocatori registrati hanno votato
- **THEN** il sistema non invia il ping

### Requirement: Chiusura alle 15:00
Il sistema SHALL chiudere il sondaggio alle 15:00 Europe/Rome. Chi non ha risposto SHALL essere considerato assente.

#### Scenario: Chiusura
- **WHEN** sono le 15:00 e il sondaggio è aperto
- **THEN** il sondaggio viene chiuso e non accetta più voti

#### Scenario: Riavvio dopo le 15:00
- **WHEN** il bot si riavvia alle 16:00 con un sondaggio di oggi ancora aperto
- **THEN** il sistema lo chiude all'avvio

### Requirement: Correzione presenze in chat privata
Il sistema SHALL permettere agli admin, in chat privata con `/presenze`, di scegliere un allenamento, anche già chiuso, e cambiare la presenza di qualsiasi giocatore con bottoni inline.

#### Scenario: Correzione dopo la chiusura
- **WHEN** alle 21:00 un admin segna presente un giocatore che non aveva votato
- **THEN** il giocatore risulta presente nelle statistiche di quell'allenamento

### Requirement: Meteo nel messaggio informativo
Il sistema SHALL includere nel messaggio informativo la previsione per luogo e ora dell'allenamento: temperatura, probabilità di pioggia e condizione. Se la previsione non è disponibile, il messaggio SHALL essere inviato comunque, senza meteo.

#### Scenario: Servizio meteo non raggiungibile
- **WHEN** alle 16:00 del giorno prima il servizio meteo non risponde
- **THEN** il sistema invia messaggio informativo e sondaggio senza la sezione meteo
