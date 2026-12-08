# Spec Delta

## MODIFIED Requirements

### Requirement: Registrazione in chat privata
Il sistema SHALL permettere a chiunque, coach e capitani compresi, di registrarsi con `/registrami` in chat privata con il bot, fornendo nome, cognome e data di nascita in formato GG/MM/AAAA. Come ultimo passo il sistema SHALL chiedere "Fai parte dello staff?" con due pulsanti, Sì e No, e salvare la risposta. Il coach SHALL registrarsi come staff. Ovunque, nel bot e nel sito, il sistema SHALL mostrare i giocatori come "Cognome Nome" e SHALL elencarli per cognome.

#### Scenario: Registrazione completa
- **WHEN** un utente invia `/registrami` in privata, risponde con nome "Mario", cognome "Rossi" e data "15/03/1998" e preme "No"
- **THEN** il sistema salva il giocatore collegato al suo account Telegram, non staff, e conferma la registrazione

#### Scenario: Registrazione del coach
- **WHEN** il coach completa `/registrami` e preme "Sì" alla domanda sullo staff
- **THEN** il sistema lo salva come staff e la conferma lo indica

#### Scenario: Comando lanciato nel gruppo
- **WHEN** un utente invia `/registrami` nel gruppo
- **THEN** il sistema risponde con un link per aprire la chat privata col bot e non avvia la registrazione nel gruppo

#### Scenario: Nuova registrazione aggiorna i dati
- **WHEN** un giocatore già registrato ripete `/registrami` con dati diversi
- **THEN** il sistema sovrascrive nome, cognome, data di nascita e staff mantenendo storico presenze

#### Scenario: Testo al posto del pulsante
- **WHEN** alla domanda sullo staff l'utente scrive un testo invece di premere un pulsante
- **THEN** il sistema ripete la domanda con i pulsanti e non salva

### Requirement: Modifica dati giocatore da parte degli admin
Il sistema SHALL permettere agli admin, in chat privata con `/giocatori`, di modificare nome, cognome, data di nascita e appartenenza allo staff di qualsiasi giocatore.

#### Scenario: Admin imposta un compleanno
- **WHEN** un admin seleziona un giocatore senza data di nascita e inserisce "02/07/2000"
- **THEN** il sistema salva la data e la usa per gli auguri

#### Scenario: Admin segna un membro dello staff
- **WHEN** un admin seleziona un giocatore non staff e preme il pulsante staff
- **THEN** il giocatore diventa staff ed esce dalle statistiche di campo e palestra

## ADDED Requirements

### Requirement: Staff escluso dalle presenze
Un membro dello staff SHALL poter votare il sondaggio campo e inviare foto palestra, ma non SHALL comparire nelle statistiche di campo e palestra: classifica, `/stats`, riepilogo mensile, premiazione e sito statistiche. Le sue presenze SHALL restare salvate, così tornano nelle statistiche se smette di essere staff. Gli utenti non registrati SHALL essere trattati come non staff.

#### Scenario: Staff con presenze
- **WHEN** un membro dello staff è presente a 4 allenamenti del mese
- **THEN** non compare in `/classifica` né tra i premiati del mese

#### Scenario: Staff torna giocatore
- **WHEN** un admin toglie il flag staff a un membro dello staff con 4 presenze nel mese
- **THEN** il giocatore compare in `/classifica` con 4 presenze
