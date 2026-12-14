# Spec Delta

## ADDED Requirements

### Requirement: Ingresso automatico per mancate risposte
Quando il contatore di mancate risposte di un giocatore arriva a 3, il sistema SHALL aggiungerlo alla lista paste con motivo "sondaggio" e SHALL riportare il suo contatore a 0, nella stessa operazione dell'ultimo strike.

#### Scenario: Terzo strike
- **WHEN** un giocatore con contatore 2 non vota entro la chiusura
- **THEN** compare nella lista paste con motivo "sondaggio" e il suo contatore è 0

#### Scenario: Secondo strike
- **WHEN** un giocatore con contatore 1 non vota entro la chiusura
- **THEN** la lista paste non cambia
