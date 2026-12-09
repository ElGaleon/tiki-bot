# Spec Delta

## Purpose

Registra allenamenti e partite punto per punto (chi era in linea, eventi di gioco, pull) e ne ricava le statistiche di gioco della squadra e di ogni giocatore, al posto del Google Sheet "Stats".

## ADDED Requirements

### Requirement: Registro delle partite
Il sistema SHALL memorizzare ogni partita con tipo (allenamento, torneo o amichevole), data, avversario e torneo facoltativi, i giocatori presenti e i suoi punti numerati da 1. Per ogni punto SHALL memorizzare la linea (attacco o difesa), i giocatori in linea, il giocatore che ha pullato con l'eventuale tempo di volo in secondi, e gli eventi di gioco per giocatore. I giocatori sono solo giocatori registrati del bot.

#### Scenario: Punto di torneo completo
- **WHEN** nel punto 4 di una partita di torneo sono in linea 7 giocatori, Rossi pulla con 7,88 s e Bianchi segna su assist di Verdi
- **THEN** il punto 4 risulta con 7 giocatori in linea, pull di Rossi da 7,88 s, un evento M per Bianchi e un evento A per Verdi

#### Scenario: Allenamento senza linee
- **WHEN** in un allenamento si registrano solo gli eventi, senza indicare chi era in linea
- **THEN** la partita è valida e i suoi eventi contano nelle statistiche

### Requirement: Codici degli eventi
Gli eventi SHALL usare i codici e i pesi della legenda: M mete +1, A assist +1, D difese +2, S giocata stella +1, F pull fuori 0, ES errori salvati −1, R drop −1, E errori −2, EG errori gravi −4. Un giocatore SHALL poter avere più eventi nello stesso punto, anche ripetuti.

#### Scenario: Eventi multipli nello stesso punto
- **WHEN** un giocatore ha nello stesso punto gli eventi D, S e S
- **THEN** il punto gli vale +4 (2 + 1 + 1)

### Requirement: Punteggio della partita
Il sistema SHALL considerare segnato dalla squadra un punto in cui un giocatore ha un evento M, e segnato dagli avversari ogni altro punto. In una partita non ancora finita l'ultimo punto senza M SHALL essere considerato in corso e non contato.

#### Scenario: Partita finita
- **WHEN** una partita finita ha 11 punti e in 7 c'è un evento M
- **THEN** il punteggio è 7–4

#### Scenario: Partita in corso
- **WHEN** una partita non finita ha 5 punti, in 3 c'è un evento M e l'ultimo non ha M
- **THEN** il punteggio è 3–1

### Requirement: Statistiche di gioco per giocatore
Per un periodo e un insieme di tipi di partita, il sistema SHALL calcolare per ogni giocatore: partite giocate, punti giocati, conteggio per codice, `+` (somma dei pesi positivi), `-` (somma dei pesi negativi), `+/-`, le medie per partita giocata e la media del tempo di volo dei suoi pull. Una partita conta come giocata se il giocatore è tra i presenti, è in linea in almeno un punto o ha almeno un evento, come le presenze del foglio.

#### Scenario: Calcolo per un giocatore
- **WHEN** in due allenamenti del periodo un giocatore ha in totale 2 M, 1 A, 1 D e 1 E
- **THEN** il sistema mostra partite 2, `+` 5, `-` −2, `+/-` 3 e `+/-` medio 1,5

#### Scenario: Presente senza eventi
- **WHEN** un giocatore è presente a due allenamenti e ha 1 M e 1 A solo nel primo
- **THEN** il sistema mostra partite 2, `+` 2 e `+` medio 1,0

#### Scenario: Filtro per tipo
- **WHEN** si chiedono le statistiche dei soli tornei e il giocatore ha eventi solo in allenamento
- **THEN** il giocatore non compare nella classifica dei tornei

### Requirement: Import dal foglio esistente
Un admin SHALL poter importare il file `.xlsx` esportato dal Google Sheet: ogni foglio partita o allenamento diventa una partita, con tipo e data ricavati dal nome del foglio. Un nuovo import dello stesso foglio SHALL sostituire la partita importata prima, senza duplicarla.

#### Scenario: Import ripetuto
- **WHEN** l'admin importa due volte lo stesso file
- **THEN** nel DB c'è una sola partita per ogni foglio

#### Scenario: Tipo dal nome del foglio
- **WHEN** il file contiene i fogli `All_170726`, `Amichevole_ItaliaU20` e `SerieA_Padova`
- **THEN** l'import crea un allenamento del 17/07/2026, un'amichevole contro "ItaliaU20" e una partita del torneo "SerieA" contro "Padova"

### Requirement: Presenti nell'import
L'import SHALL ricavare i presenti di ogni foglio: in un allenamento i giocatori contati nella colonna `PRIORITÀ`, in una partita i giocatori con una linea A/D assegnata.

#### Scenario: Presenti di un allenamento
- **WHEN** in un foglio allenamento la colonna `PRIORITÀ` vale 1 per Rossi e Bianchi e 0 per Verdi, e solo Rossi ha eventi
- **THEN** la partita importata ha come presenti Rossi e Bianchi

### Requirement: Data delle partite senza data nel nome
Per un foglio partita senza data nel nome, l'import SHALL usare la data del primo foglio allenamento che lo segue nel file (i fogli vanno dal più recente al più vecchio, quindi è l'allenamento precedente più vicino nel tempo; se nessun allenamento lo segue, quella dell'ultimo che lo precede) e SHALL elencare la partita negli avvisi come "data stimata".

#### Scenario: Data stimata
- **WHEN** nel file il foglio `SerieA_Padova` viene subito prima di `All_040626`
- **THEN** la partita contro "Padova" ha data 04/06/2026 e compare negli avvisi come data stimata

### Requirement: Nomi non riconosciuti nell'import
L'import SHALL associare i nomi del foglio ("Cognome Nome", eventuale suffisso "(E)" ignorato) ai giocatori registrati. Un nome non associato SHALL comparire in un elenco di avvisi alla fine dell'import, i suoi eventi SHALL essere saltati e l'import SHALL proseguire.

#### Scenario: Nome sconosciuto
- **WHEN** un foglio contiene "Rossi Mario", che non corrisponde a nessun giocatore registrato
- **THEN** l'import termina, gli altri giocatori sono importati e l'avviso elenca "Rossi Mario" con il numero di eventi saltati

### Requirement: Statistiche di gioco in /mie_stats
`/mie_stats` SHALL mostrare, oltre a presenze campo e palestra, le statistiche di gioco del giocatore nello stesso periodo: partite giocate, M, A, D, `+/-` totale e medio per partita. Senza partite giocate nel periodo SHALL indicare che non ci sono statistiche di gioco.

#### Scenario: Giocatore con partite
- **WHEN** un giocatore con 3 partite giocate nella stagione invia `/mie_stats`
- **THEN** il messaggio mostra anche partite 3, i suoi M, A, D e il `+/-` totale e medio

#### Scenario: Giocatore senza partite
- **WHEN** un giocatore senza eventi né punti giocati nella stagione invia `/mie_stats`
- **THEN** il messaggio indica che non ci sono statistiche di gioco

### Requirement: Pagina Partite sul sito
Il sito delle statistiche SHALL avere una pagina "Partite" con la classifica dei giocatori per `+/-` nel periodo e per i tipi di partita scelti, ordinabile per ogni colonna, e il dettaglio di una partita: punteggio, eventi per giocatore e per punto, pull.

#### Scenario: Classifica dei tornei
- **WHEN** un visitatore apre "Partite", sceglie il tipo "Torneo" e la stagione
- **THEN** vede la classifica dei giocatori con le statistiche dei soli tornei della stagione

#### Scenario: Dettaglio partita
- **WHEN** un visitatore sceglie una partita di torneo finita
- **THEN** vede il punteggio, gli eventi di ogni giocatore per punto e i pull con i tempi di volo
