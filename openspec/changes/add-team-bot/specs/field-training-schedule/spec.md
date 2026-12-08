# Spec Delta

## Purpose

Gestisce il calendario degli allenamenti in campo: allenamenti ricorrenti settimanali più variazioni, extra e annullamenti decisi da coach e capitani.

## ADDED Requirements

### Requirement: Allenamenti ricorrenti
Il sistema SHALL permettere agli admin, in chat privata con `/ricorrenti`, di creare, modificare e disattivare allenamenti ricorrenti. Ogni allenamento ha giorno della settimana, orario, nome del luogo e coordinate.

#### Scenario: Creazione ricorrenza
- **WHEN** un admin crea una ricorrenza il martedì alle 20:00 al "Parco Nord"
- **THEN** il sistema pianifica un allenamento ogni martedì alle 20:00 al Parco Nord

#### Scenario: Disattivazione ricorrenza
- **WHEN** un admin disattiva la ricorrenza del martedì
- **THEN** il sistema non pianifica più allenamenti futuri per quella ricorrenza

### Requirement: Variazione di un singolo allenamento
Il sistema SHALL permettere agli admin di cambiare orario o luogo di un singolo allenamento futuro senza modificare la ricorrenza. Una successiva modifica della ricorrenza SHALL NOT sovrascrivere quell'allenamento.

#### Scenario: Spostamento di orario
- **WHEN** un admin sposta l'allenamento di martedì 02/12 alle 21:00
- **THEN** quel martedì l'allenamento risulta alle 21:00 e gli altri martedì restano alle 20:00

#### Scenario: Variazione a sondaggio aperto
- **WHEN** un admin cambia luogo o orario dell'allenamento di oggi dopo l'apertura del sondaggio
- **THEN** il topic campo riceve un avviso di variazione con il meteo aggiornato per il nuovo luogo e orario, se disponibile

### Requirement: Allenamento extra
Il sistema SHALL permettere agli admin di creare un allenamento singolo, non ricorrente, con data, orario e luogo.

#### Scenario: Extra creato in giornata
- **WHEN** un admin crea alle 10:00 un allenamento extra per oggi
- **THEN** il sistema invia subito il sondaggio di presenza per quell'allenamento

### Requirement: Annullamento
Il sistema SHALL permettere agli admin di annullare un allenamento. Gli allenamenti annullati SHALL essere esclusi dalle statistiche.

#### Scenario: Annullamento prima dell'apertura del sondaggio
- **WHEN** un admin annulla l'allenamento di domani prima delle 16:00
- **THEN** alle 16:00 il sistema non invia il sondaggio per quell'allenamento

#### Scenario: Annullamento con sondaggio aperto
- **WHEN** un admin annulla l'allenamento di oggi alle 11:00
- **THEN** il sistema chiude il sondaggio e pubblica un avviso di annullamento nel topic campo
