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
Il sito SHALL avere una barra laterale con la scelta della pagina tra "Statistiche", "Anno" e "Giocatore", e i filtri "Persone" (di default tutti i giocatori, staff esclusi) e "Tipo evento" ("Allenamento", "Palestra", di default entrambi). Il link mandato da `/sito` SHALL aprire "Statistiche". Ogni pagina SHALL mostrare in alto la percentuale di presenze totale, al campo e in palestra dei dati filtrati.

#### Scenario: Menu
- **WHEN** un giocatore apre il link
- **THEN** vede "Statistiche" delle ultime 4 settimane e può scegliere "Anno" o "Giocatore"

### Requirement: Eventi contati
Il sito SHALL contare come eventi gli allenamenti tenuti, con gli stessi criteri di `/stats`, e due eventi palestra per ogni settimana ISO con il giovedì nel periodo, uno per check-in dell'obiettivo settimanale. Il k-esimo evento palestra della settimana SHALL essere presente se il giocatore ha almeno k check-in quella settimana; i check-in oltre il secondo non contano. Un evento palestra mancato SHALL contare come assenza a settimana finita, per ogni giocatore e anche se non è mai andato in palestra, come `/stats`. Un allenamento senza risposta SHALL contare come assenza. Ogni allenamento tenuto SHALL contare per ogni giocatore, anche prima della sua registrazione, come `/stats`.

#### Scenario: Check-in oltre l'obiettivo
- **WHEN** Luca ha fatto 3 check-in in una settimana finita e Mario nessuno
- **THEN** Luca ha 2 presenze palestra su 2 e Mario 0 su 2

#### Scenario: Settimana in corso
- **WHEN** nella settimana in corso Luca ha fatto 1 check-in e Mario nessuno
- **THEN** Luca ha 1 presenza palestra su 1 e a Mario non viene contata nessuna assenza

#### Scenario: Mai in palestra
- **WHEN** Mario non ha mai fatto palestra e nel periodo ci sono 4 settimane finite
- **THEN** Mario ha 0 presenze palestra su 8, cioè 0%

#### Scenario: Allenamenti prima della registrazione
- **WHEN** un admin ha segnato un giocatore presente a un allenamento precedente alla sua registrazione e a un altro non ha segnato niente
- **THEN** il primo conta come presenza e l'altro come assenza

### Requirement: Statistiche di squadra
La pagina "Statistiche" SHALL mostrare tre tabelle, "Totale", "Presenze Campo" e "Presenze Palestra", con per ogni giocatore presenze, assenze, eventi e percentuale, ordinate per percentuale decrescente e, a parità, per cognome. Griglia e scelta del giocatore SHALL elencare i giocatori per cognome. Le percentuali SHALL essere verdi da 78%, gialle da 63% e rosse sotto. Il periodo SHALL essere scelto tra "Ultime N settimane" (di default 4), "Range date" e "Tutta la stagione", sempre limitato alla stagione.

#### Scenario: Ultime settimane
- **WHEN** un giocatore apre "Statistiche" senza filtri
- **THEN** il sito mostra le tabelle delle ultime 4 settimane fino a oggi

#### Scenario: Periodo scelto
- **WHEN** un giocatore sceglie un range di date
- **THEN** le tabelle contano solo gli eventi di quel range

#### Scenario: Periodo non valido
- **WHEN** la data di inizio è dopo la data di fine
- **THEN** il sito segnala il periodo non valido

#### Scenario: Stagione
- **WHEN** è impostata una stagione e un giocatore sceglie "Tutta la stagione"
- **THEN** il sito conta dall'inizio della stagione a oggi

#### Scenario: Filtro persone
- **WHEN** un giocatore lascia solo Luca in "Persone"
- **THEN** percentuali e tabelle contano solo Luca

#### Scenario: Filtro tipo evento
- **WHEN** un giocatore lascia solo "Allenamento" in "Tipo evento"
- **THEN** la percentuale totale conta solo gli allenamenti

### Requirement: Presenze della stagione
La pagina "Anno" SHALL mostrare una griglia con una riga per giocatore e una colonna per ogni evento delle settimane scelte, con una casella spuntata se presente, vuota se assente e nessuna casella se l'evento non conta per lui. Le colonne di una nuova settimana SHALL essere separate da un bordo. A destra SHALL mostrare le percentuali totale, campo e palestra di tutta la stagione. Di default SHALL mostrare le ultime 4 settimane.

#### Scenario: Griglia della settimana
- **WHEN** un giocatore sceglie la settimana del 30/11
- **THEN** la griglia ha la colonna dell'allenamento del 3/12 con Mario e Luca spuntati, poi due colonne "Pal", e le percentuali della stagione

### Requirement: Scheda del giocatore
La pagina "Giocatore" SHALL mostrare, per il giocatore scelto e tutta la stagione, presenze, assenze, eventi e percentuale per tipo di evento, tre grafici a torta (totale, campo, palestra) che confrontano il giocatore con la squadra, e l'elenco dei suoi eventi con presente o assente.

#### Scenario: Scheda
- **WHEN** un giocatore apre la scheda di Luca
- **THEN** il sito mostra i suoi conteggi per tipo e i suoi eventi, dal più recente
