# Spec Delta

## ADDED Requirements

### Requirement: Strike per mancata risposta
Alla chiusura del sondaggio di un allenamento non annullato, il sistema SHALL aumentare di 1 il contatore di ogni giocatore registrato, non staff, senza risposta (né voto né correzione admin). Il contatore SHALL andare da 0 a 3. Un voto ritirato prima della chiusura equivale a nessuna risposta. Per un allenamento annullato il sistema SHALL non assegnare strike. Gli strike SHALL essere assegnati una sola volta per allenamento, anche dopo un riavvio.

#### Scenario: Giocatore che non vota
- **WHEN** alle 15:00 un giocatore con contatore 1 non ha risposto
- **THEN** il suo contatore diventa 2

#### Scenario: Correzione admin prima della chiusura
- **WHEN** un admin segna presente un giocatore prima delle 15:00 e il giocatore non ha votato
- **THEN** il suo contatore non cambia

#### Scenario: Staff senza voto
- **WHEN** alle 15:00 un membro dello staff non ha risposto
- **THEN** il suo contatore non cambia

#### Scenario: Allenamento annullato
- **WHEN** un allenamento viene annullato e il sondaggio si chiude
- **THEN** nessun contatore cambia

#### Scenario: Riavvio dopo la chiusura
- **WHEN** il bot si riavvia dopo la chiusura del sondaggio di oggi
- **THEN** nessun contatore aumenta una seconda volta

### Requirement: Messaggio dei non votanti
Alla chiusura il sistema SHALL pubblicare nel topic campo, in risposta al sondaggio, un solo messaggio con i giocatori che hanno preso uno strike e il loro contatore (es. "2/3"). Chi raggiunge 3 SHALL essere indicato come aggiunto alla lista paste. Senza non votanti il sistema SHALL non inviare nulla.

#### Scenario: Due non votanti
- **WHEN** alle 15:00 due giocatori non hanno risposto
- **THEN** un solo messaggio li menziona entrambi con il rispettivo contatore

#### Scenario: Tutti hanno risposto
- **WHEN** alle 15:00 tutti i giocatori hanno risposto
- **THEN** il sistema non invia il messaggio
