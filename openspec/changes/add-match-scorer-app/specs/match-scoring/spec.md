# Spec Delta

## Purpose

Permette agli admin di registrare allenamenti e partite punto per punto da una Mini App Telegram, sia live a bordo campo con rete instabile sia dopo la partita guardando il video.

## ADDED Requirements

### Requirement: Apertura della Mini App
Il sistema SHALL rispondere a `/partita`, solo in chat privata e solo a un admin del gruppo, con un pulsante che apre la Mini App di inserimento. A un utente che non è admin SHALL rispondere che il comando è riservato agli admin.

#### Scenario: Admin in privato
- **WHEN** un admin invia `/partita` in chat privata
- **THEN** il bot risponde con un pulsante che apre la Mini App

#### Scenario: Non admin
- **WHEN** un giocatore che non è admin invia `/partita` in privato
- **THEN** il bot risponde che il comando è riservato agli admin e non mostra il pulsante

### Requirement: Accesso ai dati solo da admin autenticati
Ogni richiesta della Mini App al server SHALL portare i dati di avvio firmati da Telegram. Il server SHALL rifiutare una richiesta con firma non valida, con dati di avvio più vecchi di 24 ore o di un utente che non è admin del gruppo al momento della richiesta, senza leggere né modificare dati.

#### Scenario: Firma alterata
- **WHEN** arriva una richiesta con i dati di avvio modificati dopo la firma
- **THEN** il server la rifiuta come non autorizzata e non salva nulla

#### Scenario: Admin rimosso
- **WHEN** un utente apre la Mini App da admin e viene tolto dagli admin del gruppo prima di salvare un punto
- **THEN** il salvataggio del punto viene rifiutato

### Requirement: Creazione e scelta della partita
Nella Mini App un admin SHALL poter creare una partita indicando tipo (allenamento, torneo o amichevole), data (oggi di default, fuso Europe/Rome), torneo e avversario facoltativi, oppure scegliere una partita esistente delle ultime settimane da continuare o correggere. L'inserimento SHALL procedere a passi, uno per schermata: tipo e dati della partita, poi presenti, poi punti; si può tornare al passo precedente.

#### Scenario: Nuova partita di torneo
- **WHEN** l'admin crea una partita di tipo torneo "SerieA" contro "Padova" senza cambiare la data
- **THEN** la partita esiste con data di oggi e la Mini App passa ai presenti e poi all'inserimento del punto 1

#### Scenario: Riprendere una partita
- **WHEN** l'admin sceglie una partita già salvata con 6 punti
- **THEN** la Mini App mostra i 6 punti salvati e propone il punto 7

### Requirement: Presenti della partita
L'admin SHALL poter indicare i giocatori presenti alla partita, che sono il denominatore delle medie di `match-stats`. Per una partita di tipo allenamento la Mini App SHALL proporre come presenti i giocatori segnati presenti all'allenamento del campo dello stesso giorno, modificabili; per gli altri tipi o senza allenamento quel giorno, nessuno.

#### Scenario: Presenti dal sondaggio
- **WHEN** Rossi e Bianchi sono presenti all'allenamento di oggi e l'admin crea una partita di tipo allenamento
- **THEN** la Mini App propone Rossi e Bianchi come presenti e l'admin può aggiungere o togliere giocatori

#### Scenario: Presenti di un torneo
- **WHEN** l'admin crea una partita di torneo e segna 12 presenti
- **THEN** la partita ha 12 presenti, che contano come partita giocata anche senza eventi

### Requirement: Chiari contro scuri in allenamento
In una partita di tipo allenamento la squadra gioca contro se stessa: l'admin SHALL poter assegnare ogni presente alla squadra dei chiari o degli scuri. Il punteggio dell'allenamento SHALL essere chiari contro scuri, contando per ogni punto la squadra di chi ha segnato la meta. Mentre segna un punto l'admin SHALL poter filtrare i giocatori per squadra. Le statistiche individuali non cambiano. Nelle partite di torneo e amichevoli non ci sono squadre né punto «loro» da assegnare a un giocatore.

#### Scenario: Assegnazione delle squadre
- **WHEN** l'admin mette Rossi nei chiari e Bianchi negli scuri, e Rossi segna il punto 1 e Bianchi i punti 2 e 3
- **THEN** la partita salva le squadre e il punteggio è chiari 1, scuri 2

#### Scenario: Squadra non valida
- **WHEN** arriva una squadra diversa da chiari o scuri, o per un giocatore non presente
- **THEN** la richiesta è rifiutata e le squadre salvate non cambiano

### Requirement: Inserimento di un punto
Per ogni punto l'admin SHALL poter indicare linea (attacco o difesa), giocatori in linea, eventi per giocatore con i codici di `match-stats` (anche più di uno e ripetuti), puller e tempo di volo. I giocatori proposti sono i giocatori registrati e non staff. La linea del punto precedente SHALL essere proposta come base del punto nuovo.

#### Scenario: Linea ripresa dal punto precedente
- **WHEN** l'admin passa dal punto 3 al punto 4
- **THEN** il punto 4 parte con gli stessi giocatori in linea del punto 3, modificabili

#### Scenario: Punto con meta e difesa
- **WHEN** nel punto l'admin segna D per Rossi, A per Verdi e M per Bianchi e salva
- **THEN** il punto risulta segnato dalla squadra e il punteggio mostrato aumenta di uno per la squadra

### Requirement: Salvataggio senza rete
La Mini App, una volta aperta, SHALL permettere di inserire punti anche senza connessione, conservandoli sul telefono e inviandoli al server appena la connessione torna, nell'ordine di inserimento. La Mini App SHALL mostrare quanti punti sono in attesa di invio.

#### Scenario: Rete assente a bordo campo
- **WHEN** la rete cade, l'admin inserisce i punti 5, 6 e 7 e poi la rete torna
- **THEN** la Mini App mostra 3 punti in attesa, poi li invia e il server ha i punti 5, 6 e 7

#### Scenario: Chiusura della Mini App con punti in attesa
- **WHEN** l'admin chiude la Mini App con punti in attesa e la riapre più tardi dallo stesso telefono
- **THEN** i punti in attesa sono ancora lì e vengono inviati

### Requirement: Invio ripetuto senza duplicati
Il salvataggio di un punto SHALL sostituire completamente il punto con lo stesso numero nella stessa partita. Inviare più volte lo stesso punto SHALL lasciare un solo punto con il contenuto dell'ultimo invio.

#### Scenario: Risposta persa
- **WHEN** il server salva il punto 5 ma la risposta non arriva al telefono e la Mini App lo reinvia
- **THEN** la partita ha un solo punto 5

### Requirement: Correzione di partite salvate
Un admin SHALL poter modificare data, tipo, torneo, avversario e stato "finita" di una partita, modificare o eliminare un punto, e inserire un punto mancante, anche in partite importate dal foglio. Eliminando un punto i punti successivi SHALL essere rinumerati.

#### Scenario: Correzione da video
- **WHEN** guardando il video l'admin cambia nel punto 8 una M da Rossi a Verdi
- **THEN** le statistiche di gioco contano la meta per Verdi e non per Rossi

#### Scenario: Eliminazione di un punto
- **WHEN** l'admin elimina il punto 3 di una partita con 10 punti
- **THEN** la partita ha 9 punti numerati da 1 a 9, con i dati dei vecchi punti 4–10 nei punti 3–9

#### Scenario: Data stimata corretta
- **WHEN** l'admin cambia la data di una partita importata con data stimata
- **THEN** la partita conta nelle statistiche del periodo della nuova data

### Requirement: Fine partita
L'admin SHALL poter chiudere la partita dalla schermata dei punti e riaprirla. Alla chiusura la Mini App SHALL mostrare il riepilogo: punteggio finale e statistiche per giocatore della partita (mete, assist, difese, errori, `+/-`). Una partita chiusa si apre sul riepilogo. Il punteggio SHALL seguire le regole di `match-stats`.

#### Scenario: Chiusura
- **WHEN** l'admin segna come finita una partita con l'ultimo punto senza M
- **THEN** quel punto conta per gli avversari nel punteggio
