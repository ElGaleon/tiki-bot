# Spec Delta

## ADDED Requirements

### Requirement: Sondaggio fissato fino alla chiusura
Quando pubblica il sondaggio di un allenamento, il sistema SHALL fissarlo nel topic campo senza notifica. Quando chiude il sondaggio, alle 15:00, al riavvio o per l'annullamento dell'allenamento, il sistema SHALL toglierlo dai messaggi fissati. Se Telegram rifiuta l'operazione, il sondaggio SHALL funzionare lo stesso.

#### Scenario: Sondaggio aperto
- **WHEN** alle 16:00 del giorno prima il sistema pubblica il sondaggio
- **THEN** il sondaggio è fissato nel topic campo

#### Scenario: Sondaggio chiuso
- **WHEN** alle 15:00 il sistema chiude il sondaggio
- **THEN** il sondaggio non è più fissato

#### Scenario: Allenamento annullato
- **WHEN** un admin annulla un allenamento con il sondaggio aperto
- **THEN** il sondaggio viene chiuso e non è più fissato
