# Spec Delta

## ADDED Requirements

### Requirement: Orario di fine obbligatorio
Quando un admin crea o modifica un allenamento ricorrente, crea un allenamento extra o modifica un singolo allenamento, il sistema SHALL richiedere l'orario come intervallo `HH:MM-HH:MM` (inizio e fine). La fine SHALL essere successiva all'inizio nello stesso giorno. Un orario senza fine o con fine non successiva SHALL essere rifiutato con un messaggio che mostra il formato corretto, e il sistema SHALL chiedere di nuovo lo stesso dato.

#### Scenario: Ricorrenza con intervallo
- **WHEN** un admin scrive `mar 20:00-22:00 Parco Nord` in `/ricorrenti`
- **THEN** il sistema salva la ricorrenza del martedì dalle 20:00 alle 22:00 al Parco Nord

#### Scenario: Extra con intervallo
- **WHEN** un admin scrive `28/11/2026 20:00-22:00 Parco Nord` in `/allenamento_extra`
- **THEN** il sistema crea l'allenamento del 28/11/2026 dalle 20:00 alle 22:00

#### Scenario: Modifica di un singolo allenamento
- **WHEN** un admin scrive `21:00-23:00 Palazzetto` in `/modifica_allenamento`
- **THEN** quell'allenamento risulta dalle 21:00 alle 23:00 al Palazzetto

#### Scenario: Fine mancante
- **WHEN** un admin scrive `mar 20:00 Parco Nord`
- **THEN** il sistema rifiuta il messaggio, mostra il formato `mar 20:00-22:00 Parco Nord` e chiede di nuovo

#### Scenario: Fine prima dell'inizio
- **WHEN** un admin scrive `mar 22:00-20:00 Parco Nord`
- **THEN** il sistema rifiuta il messaggio e chiede una fine successiva all'inizio

### Requirement: Fine seguita dalle sessioni della ricorrenza
Le sessioni pianificate da una ricorrenza SHALL avere lo stesso orario di fine della ricorrenza. Quando un admin modifica una ricorrenza, le sessioni future non modificate singolarmente e senza sondaggio SHALL prendere il nuovo orario di fine.

#### Scenario: Ricorrenza modificata
- **WHEN** un admin cambia la ricorrenza del martedì da `20:00-22:00` a `20:00-22:30`
- **THEN** i prossimi martedì non modificati a mano risultano dalle 20:00 alle 22:30

### Requirement: Visualizzazione dell'orario di fine
Il sistema SHALL mostrare l'orario come intervallo `inizio–fine` nel messaggio informativo e nella domanda del sondaggio del campo, nella risposta a `/allenamento`, nel messaggio passaggi e negli elenchi di allenamenti mostrati agli admin. Per gli allenamenti salvati prima di questa modifica, senza orario di fine, il sistema SHALL mostrare solo l'inizio.

#### Scenario: Sondaggio con intervallo
- **WHEN** alle 16:00 del giorno prima parte il sondaggio di un allenamento dalle 20:00 alle 22:00
- **THEN** il messaggio informativo e la domanda del sondaggio mostrano 20:00–22:00

#### Scenario: Allenamento senza fine
- **WHEN** viene mostrato un allenamento salvato senza orario di fine, alle 20:00
- **THEN** il sistema mostra solo 20:00
