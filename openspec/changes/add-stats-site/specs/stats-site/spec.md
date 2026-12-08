# Spec Delta

## ADDED Requirements

### Requirement: Link al sito
Il sistema SHALL mandare con `/sito`, in chat privata e solo a un giocatore registrato, il link segreto al sito statistiche. A un utente non registrato SHALL chiedere di registrarsi. Nel gruppo SHALL rispondere di usare il comando in privato, senza mostrare il link. Se il sito non è configurato SHALL dirlo.

#### Scenario: Giocatore registrato
- **WHEN** un giocatore registrato scrive `/sito` in privato
- **THEN** il sistema risponde con il link al sito

#### Scenario: Utente non registrato
- **WHEN** un utente non registrato scrive `/sito` in privato
- **THEN** il sistema gli chiede di registrarsi con `/registrami` e non manda il link

#### Scenario: Comando nel gruppo
- **WHEN** un giocatore scrive `/sito` nel gruppo
- **THEN** il sistema risponde di scrivere `/sito` in privato e non mostra il link

#### Scenario: Sito non configurato
- **WHEN** un giocatore registrato scrive `/sito` e il sito non ha indirizzo o token configurati
- **THEN** il sistema risponde che il sito non è disponibile

### Requirement: Accesso con link segreto
Il sito SHALL essere servito solo sotto il percorso `/s/<token>/` con il token configurato. Ogni altro percorso SHALL ricevere 404 senza dati.

#### Scenario: Token sbagliato
- **WHEN** qualcuno apre il sito con un token diverso da quello configurato
- **THEN** il sito risponde 404 e non mostra nomi né presenze

### Requirement: Pagine del sito
Il sito SHALL avere un menu con le pagine "Presenze campo", "Presenze palestra", "Statistiche" e "Giocatore". Il link mandato da `/sito` SHALL aprire "Presenze campo" sul mese corrente.

#### Scenario: Menu
- **WHEN** un giocatore apre il link
- **THEN** vede "Presenze campo" del mese corrente e il menu con le altre pagine

### Requirement: Statistiche con filtri
La pagina "Statistiche" SHALL mostrare la classifica campo e palestra con gli stessi conteggi di `/stats` e i grafici dell'andamento. Il sito SHALL permettere di filtrare per periodo (date, mese corrente, mese scorso, stagione), per giocatori e di ordinare per presenze, percentuale o nome. Senza filtri SHALL mostrare il mese corrente, tutti i giocatori, ordinati per presenze.

#### Scenario: Mese corrente
- **WHEN** un giocatore apre "Statistiche" senza filtri
- **THEN** il sito mostra la classifica dal primo giorno del mese a oggi

#### Scenario: Periodo scelto
- **WHEN** un giocatore sceglie un periodo
- **THEN** il sito mostra la classifica di quel periodo

#### Scenario: Periodo non valido
- **WHEN** la data di inizio è dopo la data di fine
- **THEN** il sito segnala il periodo non valido

#### Scenario: Stagione
- **WHEN** è impostata una stagione e un giocatore sceglie la scorciatoia "Stagione"
- **THEN** il sito mostra la classifica dall'inizio della stagione a oggi

#### Scenario: Filtro giocatori
- **WHEN** un giocatore sceglie solo Luca
- **THEN** classifica e grafici contano solo Luca

#### Scenario: Ordinamento per nome
- **WHEN** un giocatore ordina per nome
- **THEN** le classifiche elencano i giocatori in ordine alfabetico per cognome (poi nome)

### Requirement: Storico del giocatore
La pagina "Giocatore" SHALL mostrare, per il giocatore e il periodo scelti, ogni allenamento tenuto dal suo ingresso con presente o assente, e i giorni di palestra.

#### Scenario: Storico
- **WHEN** un giocatore apre lo storico di Mario
- **THEN** il sito elenca gli allenamenti del periodo con la presenza di Mario e i suoi giorni di palestra

### Requirement: Andamento nel tempo
Il sito SHALL mostrare, nelle statistiche e nella pagina del giocatore, un grafico per settimana delle presenze al campo e uno dei check-in palestra.

#### Scenario: Grafico settimanale
- **WHEN** nel periodo ci sono presenze in due settimane diverse
- **THEN** il grafico del campo ha una colonna per settimana con il numero di presenze

### Requirement: Presenze campo mensili
La pagina "Presenze campo" SHALL mostrare per un mese una colonna per ogni allenamento tenuto e una riga per giocatore, con chi era presente. Il sito SHALL permettere di passare al mese precedente e al successivo, ma non oltre il mese corrente. Un mese non valido o futuro SHALL mostrare il mese corrente.

#### Scenario: Presenti a un allenamento
- **WHEN** un giocatore apre le presenze campo di novembre
- **THEN** la colonna dell'allenamento del 26/11 segna presenti solo i giocatori presenti quel giorno

#### Scenario: Navigazione tra i mesi
- **WHEN** un giocatore apre le presenze campo di novembre
- **THEN** il sito offre il link a ottobre e a dicembre, e nel mese corrente non offre il mese successivo

#### Scenario: Mese non valido
- **WHEN** il mese richiesto non è valido o è futuro
- **THEN** il sito mostra il mese corrente

### Requirement: Presenze palestra mensili
La pagina "Presenze palestra" SHALL mostrare per ogni settimana ISO del mese due colonne, "Pale 1" e "Pale 2", con il giorno del primo e del secondo check-in del giocatore. I check-in oltre il secondo SHALL essere indicati come extra in "Pale 2". La navigazione tra i mesi SHALL funzionare come per le presenze campo.

#### Scenario: Palestra della settimana
- **WHEN** Luca ha fatto palestra giovedì, venerdì e sabato della stessa settimana
- **THEN** in quella settimana "Pale 1" mostra giovedì, "Pale 2" mostra venerdì con un check-in extra

### Requirement: Riepilogo del mese
In fondo a ciascuna tabella di presenze il sito SHALL mostrare il riepilogo del mese: per ogni giocatore il totale e la percentuale con gli stessi criteri delle statistiche, e una riga di squadra con i totali per colonna e la statistica di gruppo del mese.

#### Scenario: Riepilogo campo
- **WHEN** a novembre c'è stato un allenamento con Mario presente e Luca assente
- **THEN** Mario ha 1/1 e 100%, Luca 0/1 e 0%, la squadra 1 presente all'allenamento e presenza di gruppo 50%

#### Scenario: Riepilogo palestra
- **WHEN** a dicembre Luca ha fatto 3 check-in nella stessa settimana e Mario nessuno
- **THEN** Luca ha 3 check-in, la riga di squadra conta 1 giocatore a "Pale 1" e 1 a "Pale 2", e 3 check-in totali
