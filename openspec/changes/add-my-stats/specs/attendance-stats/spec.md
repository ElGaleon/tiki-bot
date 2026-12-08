# Spec Delta

## ADDED Requirements

### Requirement: Statistiche personali
Il sistema SHALL rispondere a `/mie_stats`, in privato o nel gruppo, con le statistiche del solo giocatore che invia il comando: presenze al campo sugli allenamenti tenuti, con percentuale, e check-in in palestra, con percentuale dell'obiettivo settimanale, calcolate come nella classifica.

#### Scenario: Giocatore a metà stagione
- **WHEN** la stagione inizia il 01/11/2026, fino al 30/11/2026 si sono tenuti 4 allenamenti, e un giocatore registrato presente a 3 invia `/mie_stats` il 30/11/2026
- **THEN** il sistema mostra il periodo dal 01/11/2026 al 30/11/2026, campo 3/4 (75%) e i suoi check-in in palestra con la percentuale dell'obiettivo

#### Scenario: Non votanti e correzioni
- **WHEN** su 4 allenamenti tenuti un giocatore non ha mai votato e un admin lo ha segnato presente in uno, e lui invia `/mie_stats` nel gruppo
- **THEN** il sistema risponde nel gruppo con campo 1/4 (25%)

### Requirement: Periodo delle statistiche personali
Il periodo di `/mie_stats` SHALL essere la stagione dall'inizio fino a oggi, o fino alla fine se la stagione è finita; senza stagione, l'ultimo anno fino a oggi. Il report SHALL mostrare le date del periodo. Se la stagione non è ancora iniziata il sistema SHALL rispondere che il periodo è fuori stagione.

#### Scenario: Stagione non ancora iniziata
- **WHEN** la stagione inizia il 01/09/2027 e un giocatore invia `/mie_stats` il 15/08/2027
- **THEN** il sistema risponde che il periodo è fuori stagione

### Requirement: Chi può vedere le statistiche personali
`/mie_stats` SHALL rispondere con statistiche solo a un giocatore registrato e non staff. A un utente non registrato SHALL chiedere di registrarsi con `/registrami`. A un membro dello staff SHALL rispondere che lo staff non è nelle statistiche.

#### Scenario: Utente non registrato
- **WHEN** un utente non registrato invia `/mie_stats`
- **THEN** il sistema gli chiede di registrarsi con `/registrami` e non mostra statistiche

#### Scenario: Staff
- **WHEN** un membro dello staff invia `/mie_stats`
- **THEN** il sistema risponde che lo staff non è nelle statistiche
