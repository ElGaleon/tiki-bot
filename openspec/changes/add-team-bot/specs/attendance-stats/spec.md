# Spec Delta

## Purpose

Fornisce statistiche di squadra sulle presenze in campo e in palestra: classifica del mese, statistiche per intervallo di date e riepilogo mensile con premiazione dei più presenti.

## ADDED Requirements

### Requirement: Classifica del mese corrente
Il sistema SHALL rispondere a `/classifica` con l'elenco dei giocatori, ordinato per valore assoluto. Per ogni giocatore mostra presenze in campo (numero e percentuale sugli allenamenti tenuti) e presenze in palestra (numero assoluto e percentuale obiettivo) del mese corrente.

#### Scenario: Classifica a metà mese
- **WHEN** un utente invia `/classifica` il 15 del mese
- **THEN** il sistema mostra i conteggi dal giorno 1 a oggi per campo e palestra

### Requirement: Statistiche per intervallo
Il sistema SHALL rispondere a `/stats GG/MM/AAAA GG/MM/AAAA` con le stesse statistiche della classifica, calcolate sull'intervallo indicato, estremi inclusi. Se le date non sono valide o la prima è successiva alla seconda, il sistema SHALL rispondere con un messaggio d'uso.

#### Scenario: Intervallo valido
- **WHEN** un utente invia `/stats 01/09/2026 30/11/2026`
- **THEN** il sistema mostra le statistiche dal 1 settembre al 30 novembre 2026

#### Scenario: Intervallo invertito
- **WHEN** un utente invia `/stats 30/11/2026 01/09/2026`
- **THEN** il sistema risponde con il formato corretto del comando

### Requirement: Percentuale campo
Il sistema SHALL calcolare la percentuale campo come presenze diviso allenamenti non annullati tenuti nell'intervallo, a partire dalla data di registrazione del giocatore.

#### Scenario: Allenamento annullato
- **WHEN** nel mese ci sono 8 allenamenti, di cui 1 annullato, e un giocatore è presente a 7
- **THEN** la sua percentuale campo è 100%

### Requirement: Riepilogo mensile con premiazione
Il sistema SHALL pubblicare il giorno 1 di ogni mese alle 09:00, nel topic generale, il riepilogo del mese precedente. Il riepilogo SHALL premiare il giocatore con più presenze in campo e quello con più presenze in palestra (numero assoluto). In caso di pari merito, SHALL premiare tutti i giocatori a pari merito.

#### Scenario: Pari merito
- **WHEN** a fine mese due giocatori hanno entrambi 9 presenze in campo, il massimo
- **THEN** il riepilogo premia entrambi per il campo

#### Scenario: Mese senza presenze
- **WHEN** nel mese precedente nessuno ha presenze in palestra
- **THEN** il riepilogo non premia nessuno per la palestra
