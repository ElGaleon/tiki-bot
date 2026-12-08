# Spec Delta

## MODIFIED Requirements

### Requirement: Formato del messaggio informativo
Il messaggio informativo del campo SHALL usare il formato unico dei messaggi sull'allenamento: una riga di titolo, poi una riga per l'orario, una per il luogo e una per il meteo. Se il luogo ha coordinate, il nome del luogo SHALL essere un link a Google Maps. Se il meteo non è disponibile, la riga del meteo SHALL dire perché. Lo stesso formato SHALL valere per l'avviso di variazione di un allenamento.

#### Scenario: Orario e luogo su righe diverse
- **WHEN** alle 16:00 del giorno prima parte il messaggio di un allenamento 20:00–22:00 al Parco Nord
- **THEN** il messaggio ha una riga con "🕗 20:00–22:00" e la riga successiva con "📍 Parco Nord"

#### Scenario: Luogo con coordinate
- **WHEN** alle 16:00 del giorno prima parte il messaggio di un allenamento in un luogo con coordinate
- **THEN** il nome del luogo è un link a Google Maps per quelle coordinate e la riga dopo il luogo riporta il meteo

#### Scenario: Luogo senza coordinate
- **WHEN** alle 16:00 del giorno prima parte il messaggio di un allenamento in un luogo senza coordinate
- **THEN** il nome del luogo compare senza link e la riga del meteo dice che la previsione non è disponibile perché manca la posizione

#### Scenario: Variazione di orario
- **WHEN** un admin sposta alle 21:00 l'allenamento di oggi con il sondaggio aperto
- **THEN** l'avviso nel topic campo ha orario, luogo e meteo su tre righe, nello stesso formato del messaggio del sondaggio

### Requirement: Meteo nel messaggio informativo
Il sistema SHALL includere nel messaggio informativo la previsione per luogo e ora dell'allenamento: temperatura, probabilità di pioggia e condizione. Se la previsione non è disponibile, il messaggio SHALL essere inviato comunque, con la riga del meteo che dice "previsione non disponibile".

#### Scenario: Servizio meteo non raggiungibile
- **WHEN** alle 16:00 del giorno prima il servizio meteo non risponde
- **THEN** il sistema invia messaggio informativo e sondaggio, con la riga del meteo "previsione non disponibile"

### Requirement: Ping ai non votanti alle 13:00
Il sistema SHALL inviare alle 13:00, nel topic campo, un unico messaggio che menziona i giocatori registrati, esclusi quelli dello staff, che non hanno ancora risposto al sondaggio aperto.

#### Scenario: Alcuni non hanno votato
- **WHEN** alle 13:00 due giocatori registrati non hanno votato
- **THEN** il sistema pubblica un messaggio che menziona entrambi

#### Scenario: Tutti hanno votato
- **WHEN** alle 13:00 tutti i giocatori registrati hanno votato
- **THEN** il sistema non invia il ping

#### Scenario: Staff che non ha votato
- **WHEN** alle 13:00 solo un membro dello staff non ha votato
- **THEN** il sistema non invia il ping

## ADDED Requirements

### Requirement: Risultati del sondaggio per lo staff
Il sistema SHALL rispondere a `/sondaggio` in chat privata, solo a membri dello staff e admin, con lo stato di ogni sondaggio campo ancora aperto: elenco dei presenti, degli assenti e dei giocatori registrati non staff che non hanno votato. Le correzioni degli admin SHALL prevalere sulle risposte. Se non ci sono sondaggi aperti, il sistema SHALL dirlo. Gli altri utenti SHALL ricevere un rifiuto.

#### Scenario: Coach prima della chiusura
- **WHEN** alle 11:00 il coach invia `/sondaggio` in privata con il sondaggio di oggi aperto
- **THEN** il sistema risponde con presenti, assenti e non votanti di quel sondaggio

#### Scenario: Membro dello staff non admin
- **WHEN** un membro dello staff che non è admin del gruppo invia `/sondaggio` in privata
- **THEN** il sistema mostra i risultati

#### Scenario: Giocatore
- **WHEN** un giocatore non staff e non admin invia `/sondaggio`
- **THEN** il sistema rifiuta il comando

#### Scenario: Nessun sondaggio aperto
- **WHEN** lo staff invia `/sondaggio` alle 16:00, dopo la chiusura
- **THEN** il sistema risponde che non ci sono sondaggi aperti

### Requirement: Voto dello staff
Un membro dello staff SHALL poter rispondere al sondaggio come un giocatore. Il voto SHALL comparire nei risultati di `/sondaggio`, ma non SHALL essere conteggiato nelle statistiche di campo.

#### Scenario: Coach presente
- **WHEN** il coach vota "Presente"
- **THEN** il coach compare tra i presenti di `/sondaggio` e non compare in `/classifica`
