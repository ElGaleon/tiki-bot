# Spec Delta

## ADDED Requirements

### Requirement: Accesso di tutti i giocatori durante l'allenamento
Mentre un allenamento al campo non annullato è in corso, `/partita` e l'API della Mini App SHALL essere usabili da ogni giocatore registrato, oltre che da coach e capitani. L'accesso SHALL valere da 30 minuti prima dell'inizio fino a 1 ora dopo la fine dell'allenamento, o 3 ore dopo l'inizio se manca l'orario di fine. Fuori da quella finestra, e per chi non è registrato, l'accesso SHALL restare riservato a coach e capitani.

#### Scenario: Giocatore durante l'allenamento
- **WHEN** alle 20:30 di un allenamento 20:00-22:00 un giocatore registrato non admin scrive `/partita`
- **THEN** il bot gli invia il pulsante della Mini App e l'API accetta le sue richieste

#### Scenario: Giocatore fuori orario
- **WHEN** alle 15:00, senza allenamenti in corso, un giocatore registrato non admin scrive `/partita`
- **THEN** il bot rifiuta il comando e l'API risponde 403

#### Scenario: Non registrato durante l'allenamento
- **WHEN** durante un allenamento una persona non registrata chiama l'API
- **THEN** l'API risponde 403

#### Scenario: Allenamento annullato
- **WHEN** l'allenamento di oggi è annullato e un giocatore registrato non admin scrive `/partita`
- **THEN** il bot rifiuta il comando

### Requirement: Avvio diretto della partita di allenamento
Mentre un allenamento al campo è in corso, la Mini App SHALL proporre come azione principale "Partita di allenamento", che apre la partita di allenamento di oggi se esiste già, oppure la crea con data di oggi e porta direttamente ai presenti, senza il passo di configurazione. Gli altri tipi di partita SHALL restare raggiungibili con un'azione secondaria. Fuori dall'allenamento, o senza rete, la Mini App SHALL mostrare la creazione completa.

#### Scenario: Durante l'allenamento
- **WHEN** durante un allenamento l'API viene interrogata sullo stato dell'allenamento
- **THEN** risponde che un allenamento è in corso, con la data di oggi

#### Scenario: Fuori orario
- **WHEN** fuori dalla finestra di un allenamento l'API viene interrogata sullo stato dell'allenamento
- **THEN** risponde che nessun allenamento è in corso
