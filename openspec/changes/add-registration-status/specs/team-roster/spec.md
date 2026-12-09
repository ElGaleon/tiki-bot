# Spec Delta

## ADDED Requirements

### Requirement: Stato delle registrazioni
Il sistema SHALL permettere agli admin, in chat privata con `/registrazioni`, di vedere l'elenco dei giocatori registrati e di quelli non registrati, ordinati per cognome e con il numero di ciascun gruppo. I non registrati SHALL essere menzionati. L'elenco SHALL contenere solo i giocatori che il bot conosce. Un non admin SHALL ricevere il messaggio di comando riservato.

#### Scenario: Admin controlla le registrazioni
- **WHEN** Mario è registrato, Ugo ha postato in palestra senza registrarsi e un admin scrive `/registrazioni` in privato
- **THEN** il sistema risponde con Mario tra i registrati e Ugo, menzionato, tra i non registrati

#### Scenario: Non admin
- **WHEN** un giocatore non admin scrive `/registrazioni` in privato
- **THEN** il sistema risponde che il comando è riservato e non mostra l'elenco
