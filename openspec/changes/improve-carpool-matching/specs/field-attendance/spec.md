# Spec Delta

## ADDED Requirements

### Requirement: Formato del messaggio informativo
Il messaggio informativo del campo SHALL mostrare un'informazione per riga: titolo, orario, luogo e, se disponibile, meteo, ciascuno su una riga diversa. Se il luogo ha coordinate, il nome del luogo SHALL essere un link a Google Maps.

#### Scenario: Orario e luogo su righe diverse
- **WHEN** alle 16:00 del giorno prima parte il messaggio di un allenamento 20:00–22:00 al Parco Nord
- **THEN** il messaggio ha una riga con "🕗 20:00–22:00" e la riga successiva con "📍 Parco Nord"

#### Scenario: Luogo con coordinate
- **WHEN** alle 16:00 del giorno prima parte il messaggio di un allenamento in un luogo con coordinate
- **THEN** il nome del luogo è un link a Google Maps per quelle coordinate

#### Scenario: Luogo senza coordinate
- **WHEN** alle 16:00 del giorno prima parte il messaggio di un allenamento in un luogo senza coordinate
- **THEN** il nome del luogo compare senza link
