# Spec Delta

## Purpose

Tiene l'anagrafica dei giocatori della squadra (nome, cognome, data di nascita) e riconosce coach e capitani, a cui riserva le funzioni di gestione.

## ADDED Requirements

### Requirement: Registrazione in chat privata
Il sistema SHALL permettere a chiunque, coach e capitani compresi, di registrarsi con `/registrami` in chat privata con il bot, fornendo nome, cognome e data di nascita in formato GG/MM/AAAA.

#### Scenario: Registrazione completa
- **WHEN** un utente invia `/registrami` in privata e risponde con nome "Mario", cognome "Rossi" e data "15/03/1998"
- **THEN** il sistema salva il giocatore collegato al suo account Telegram e conferma la registrazione

#### Scenario: Comando lanciato nel gruppo
- **WHEN** un utente invia `/registrami` nel gruppo
- **THEN** il sistema risponde con un link per aprire la chat privata col bot e non avvia la registrazione nel gruppo

#### Scenario: Nuova registrazione aggiorna i dati
- **WHEN** un giocatore già registrato ripete `/registrami` con dati diversi
- **THEN** il sistema sovrascrive nome, cognome e data di nascita mantenendo storico presenze

### Requirement: Validazione dati di registrazione
Il sistema SHALL rifiutare nomi o cognomi vuoti o più lunghi di 50 caratteri. SHALL rifiutare anche date di nascita inesistenti, in formato diverso da GG/MM/AAAA, o corrispondenti a un'età fuori dall'intervallo 5-100 anni. In questi casi chiede di nuovo il dato.

#### Scenario: Data non valida
- **WHEN** l'utente inserisce "31/02/1998" come data di nascita
- **THEN** il sistema segnala l'errore e chiede nuovamente la data senza salvare

### Requirement: Giocatori non registrati
Il sistema SHALL creare un giocatore non registrato, con il nome dell'account Telegram, quando un utente sconosciuto vota un sondaggio campo o invia una foto palestra. Le sue presenze SHALL essere conteggiate.

#### Scenario: Voto di utente sconosciuto
- **WHEN** un utente mai registrato vota "Presente" al sondaggio campo
- **THEN** il sistema crea il giocatore come non registrato e registra la sua presenza

#### Scenario: Registrazione successiva
- **WHEN** quel giocatore poi completa `/registrami`
- **THEN** le presenze già raccolte restano associate a lui

### Requirement: Coach e capitani coincidono con gli admin del gruppo
Il sistema SHALL considerare coach o capitano, cioè admin del bot, ogni utente che è amministratore del gruppo configurato. Lo status può essere verificato con un ritardo massimo di 5 minuti.

#### Scenario: Non admin usa un comando riservato
- **WHEN** un utente che non è amministratore del gruppo invia `/presenze` in privata
- **THEN** il sistema risponde che il comando è riservato a coach e capitani e non esegue l'azione

#### Scenario: Admin perde i permessi durante una correzione
- **WHEN** un admin rimosso dagli amministratori preme un bottone di correzione dopo la scadenza della cache
- **THEN** il sistema rifiuta l'azione

### Requirement: Modifica dati giocatore da parte degli admin
Il sistema SHALL permettere agli admin, in chat privata con `/giocatori`, di modificare nome, cognome e data di nascita di qualsiasi giocatore.

#### Scenario: Admin imposta un compleanno
- **WHEN** un admin seleziona un giocatore senza data di nascita e inserisce "02/07/2000"
- **THEN** il sistema salva la data e la usa per gli auguri
