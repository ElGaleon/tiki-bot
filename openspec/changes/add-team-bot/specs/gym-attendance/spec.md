# Spec Delta

## Purpose

Conta le presenze in palestra a partire dalle foto che gli atleti inviano nel topic palestra, misura il rispetto dell'obiettivo di 2 palestre a settimana e permette correzioni agli admin.

## ADDED Requirements

### Requirement: Check-in da foto
Il sistema SHALL registrare una presenza in palestra quando un atleta invia una foto nel topic palestra. Il sistema SHALL conteggiare al massimo una presenza per atleta per giorno di calendario Europe/Rome.

#### Scenario: Prima foto del giorno
- **WHEN** un atleta invia una foto nel topic palestra
- **THEN** il sistema registra una presenza per oggi e reagisce al messaggio con 🔥

#### Scenario: Seconda foto nello stesso giorno
- **WHEN** lo stesso atleta invia un'altra foto o un album nello stesso giorno
- **THEN** il conteggio non aumenta

#### Scenario: Foto in un altro topic
- **WHEN** un atleta invia una foto nel topic generale
- **THEN** il sistema non registra presenze in palestra

#### Scenario: Foto inoltrata
- **WHEN** un atleta inoltra nel topic palestra una foto di un altro messaggio
- **THEN** il sistema non registra presenze

### Requirement: Percentuale obiettivo settimanale
Il sistema SHALL calcolare la percentuale palestra con un obiettivo fisso di 2 presenze per settimana ISO, da lunedì a domenica. Ogni settimana contribuisce al massimo 2 presenze, quindi il tetto è il 100%. Contano solo le settimane terminate, con il giovedì nell'intervallo richiesto, a partire dalla settimana di registrazione.

#### Scenario: Settimana sopra obiettivo
- **WHEN** un atleta fa 3 palestre in una settimana e 1 nella successiva
- **THEN** la percentuale sulle due settimane è 75% (2+1 su 4)

#### Scenario: Nessuna settimana terminata
- **WHEN** l'intervallo richiesto non contiene settimane terminate
- **THEN** la percentuale palestra è mostrata come "n/d"

### Requirement: Correzione palestra da admin
Il sistema SHALL permettere agli admin, in chat privata con `/palestra_correggi`, di aggiungere o rimuovere la presenza in palestra di un giocatore in una data specifica.

#### Scenario: Foto cancellata
- **WHEN** un admin rimuove la presenza palestra di un giocatore per il 20/11
- **THEN** quella presenza non è più conteggiata nelle statistiche
