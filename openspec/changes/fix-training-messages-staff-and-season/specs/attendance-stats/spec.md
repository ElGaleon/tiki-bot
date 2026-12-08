# Spec Delta

## MODIFIED Requirements

### Requirement: Percentuale campo
Il sistema SHALL calcolare la percentuale campo come presenze diviso allenamenti non annullati tenuti nel periodo conteggiato. Il denominatore SHALL essere lo stesso per tutti i giocatori, anche per chi si è registrato dopo l'inizio del periodo. Contano solo le presenze in allenamenti tenuti nel periodo, quindi la percentuale non SHALL mai superare il 100%, anche dopo una correzione degli admin.

#### Scenario: Allenamento annullato
- **WHEN** nel mese ci sono 8 allenamenti, di cui 1 annullato, e un giocatore è presente a 7
- **THEN** la sua percentuale campo è 100%

#### Scenario: Denominatore uguale per tutti
- **WHEN** nel mese si sono tenuti 8 allenamenti e un giocatore registrato a metà mese è presente a 3
- **THEN** la classifica mostra 3/8 per lui e /8 per tutti gli altri

#### Scenario: Correzione su un allenamento prima della registrazione
- **WHEN** un admin segna presente, in un allenamento del giorno 2, un giocatore registrato il giorno 10, presente anche agli altri 7 allenamenti del mese
- **THEN** la classifica mostra 8/8 (100%) e non una percentuale sopra il 100%

### Requirement: Statistiche per intervallo
Il sistema SHALL rispondere a `/stats <inizio> <fine>` con le stesse statistiche della classifica, calcolate sull'intervallo indicato, estremi inclusi. Le date SHALL essere in formato `GG/MM/AA` o `GG/MM/AAAA`, come per `/stagione` e `/allenamento`. Se le date non sono valide o la prima è successiva alla seconda, il sistema SHALL rispondere con un messaggio d'uso.

#### Scenario: Intervallo valido
- **WHEN** un utente invia `/stats 01/09/2026 30/11/2026`
- **THEN** il sistema mostra le statistiche dal 1 settembre al 30 novembre 2026

#### Scenario: Anno a due cifre
- **WHEN** un utente invia `/stats 01/09/26 30/11/26`
- **THEN** il sistema mostra le statistiche dal 1 settembre al 30 novembre 2026

#### Scenario: Intervallo invertito
- **WHEN** un utente invia `/stats 30/11/2026 01/09/2026`
- **THEN** il sistema risponde con il formato corretto del comando

## ADDED Requirements

### Requirement: Conteggio limitato alla stagione
Con una stagione impostata, il periodo conteggiato di `/classifica`, `/stats`, del riepilogo mensile e del sito SHALL essere l'intersezione tra il periodo richiesto e la stagione, estremi inclusi. Il report SHALL mostrare le date di questo periodo, o dire che il periodo è fuori stagione se l'intersezione è vuota. Senza stagione, il periodo conteggiato SHALL essere quello richiesto.

#### Scenario: Mese di inizio stagione
- **WHEN** la stagione inizia il 15/09/2026 e un utente invia `/classifica` il 30/09/2026
- **THEN** il report conta dal 15/09/2026 al 30/09/2026 e lo mostra nelle date

#### Scenario: Stats a cavallo della fine stagione
- **WHEN** la stagione finisce il 30/06/2027 e un utente invia `/stats 01/06/2027 31/07/2027`
- **THEN** il report conta dal 01/06/2027 al 30/06/2027

#### Scenario: Periodo fuori stagione
- **WHEN** la stagione va dal 01/09/2026 al 30/06/2027 e un utente invia `/stats 01/07/2027 31/07/2027`
- **THEN** il sistema risponde che il periodo è fuori stagione

#### Scenario: Riepilogo di un mese fuori stagione
- **WHEN** il 1 agosto il mese precedente è tutto fuori stagione
- **THEN** il sistema non pubblica il riepilogo mensile

### Requirement: Staff escluso dalle statistiche
Il sistema SHALL escludere i membri dello staff da classifica, `/stats`, riepilogo mensile, premiazione, totali di squadra e sito statistiche, sia per il campo sia per la palestra.

#### Scenario: Coach con più presenze di tutti
- **WHEN** il coach, staff, ha 10 presenze nel mese e il giocatore migliore ne ha 9
- **THEN** la premiazione del campo va al giocatore con 9 presenze
