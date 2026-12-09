# Spec Delta

## ADDED Requirements

### Requirement: Compiti dei responsabili materiale
Ogni messaggio dei responsabili materiale nel topic campo, alla chiusura del sondaggio e dopo `/responsabili`, SHALL elencare sotto il titolo "Compiti responsabili materiale" questi compiti:
- Gestire le chiavi del campo
- Chiudere luci e spogliatoi a fine allenamento
- Preoccuparsi che lo spogliatoio vada chiuso
- Raccogliere tutti cinesini e dischi
- Contare i dischi a fine allenamento
- Mettere via la sacca con dentro tutti cinesini e dischi

#### Scenario: Responsabili alla chiusura
- **WHEN** alle 15:00 il sistema pubblica i responsabili materiale
- **THEN** il messaggio contiene i compiti dei responsabili
