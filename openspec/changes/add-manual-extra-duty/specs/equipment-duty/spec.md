# Spec Delta

## ADDED Requirements

### Requirement: Aggiunta manuale di un responsabile extra
Un admin SHALL poter aggiungere con `/responsabile_extra`, in chat privata, un giocatore non staff e non ancora responsabile ai responsabili materiale dell'ultimo allenamento tenuto negli ultimi 30 giorni, qualunque sia la sua risposta al sondaggio. Il giocatore SHALL essere aggiunto come extra, senza sostituire nessuno, e il sistema SHALL annunciarlo nel topic campo in risposta al sondaggio. A chi non è admin o scrive nel gruppo SHALL rispondere come per gli altri comandi admin.

#### Scenario: Giocatore presente aggiunto
- **WHEN** un admin sceglie con `/responsabile_extra` un giocatore che aveva votato presente e non è tra i responsabili
- **THEN** il giocatore diventa responsabile extra e il bot lo annuncia nel topic campo

#### Scenario: Nessun allenamento tenuto
- **WHEN** un admin lancia `/responsabile_extra` senza allenamenti tenuti negli ultimi 30 giorni
- **THEN** il sistema risponde in privato che non ci sono allenamenti

#### Scenario: Non admin
- **WHEN** un giocatore non admin lancia `/responsabile_extra`
- **THEN** il sistema rifiuta il comando
