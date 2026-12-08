# Spec Delta

## MODIFIED Requirements

### Requirement: Percentuale obiettivo settimanale
Il sistema SHALL calcolare la percentuale palestra con un obiettivo fisso di 2 presenze per settimana ISO, da lunedì a domenica. Ogni settimana contribuisce al massimo 2 presenze, quindi il tetto è il 100%. Contano solo le settimane terminate, con il giovedì nel periodo conteggiato. Le settimane contate SHALL essere le stesse per tutti i giocatori, anche per chi si è registrato dopo l'inizio del periodo.

#### Scenario: Settimana sopra obiettivo
- **WHEN** un atleta fa 3 palestre in una settimana e 1 nella successiva
- **THEN** la percentuale sulle due settimane è 75% (2+1 su 4)

#### Scenario: Nessuna settimana terminata
- **WHEN** l'intervallo richiesto non contiene settimane terminate
- **THEN** la percentuale palestra è mostrata come "n/d"

#### Scenario: Registrazione a metà periodo
- **WHEN** nel periodo ci sono 4 settimane terminate e un atleta registrato nella terza fa 2 palestre in ciascuna delle ultime due
- **THEN** la sua percentuale è 50% (4 su 8)
