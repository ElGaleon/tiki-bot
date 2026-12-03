# Spec Delta

## ADDED Requirements

### Requirement: Formato del messaggio informativo
Il messaggio informativo del campo SHALL mostrare un'informazione per riga: titolo, orario, luogo e, se disponibile, meteo, ciascuno su una riga diversa.

#### Scenario: Orario e luogo su righe diverse
- **WHEN** alle 07:00 parte il messaggio di un allenamento 20:00–22:00 al Parco Nord
- **THEN** il messaggio ha una riga con "🕗 20:00–22:00" e la riga successiva con "📍 Parco Nord"
