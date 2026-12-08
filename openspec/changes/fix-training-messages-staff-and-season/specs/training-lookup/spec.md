# Spec Delta

## MODIFIED Requirements

### Requirement: Consultazione dell'allenamento di un giorno
Il sistema SHALL rispondere a `/allenamento <giorno>`, nel gruppo configurato e in chat privata, per qualsiasi utente. `<giorno>` SHALL essere `oggi`, `domani`, `GG/MM/AA` o `GG/MM/AAAA`, con date in Europe/Rome. La risposta SHALL elencare gli allenamenti di quel giorno in ordine di orario, ciascuno nel formato unico dei messaggi sull'allenamento: orario, luogo (link a Google Maps se sono note le coordinate) e meteo, su righe diverse, più l'indicazione "annullato" se annullato.

#### Scenario: Allenamento oggi
- **WHEN** un utente invia `/allenamento oggi` in un giorno con allenamento alle 20:00 al Parco Nord con coordinate
- **THEN** il sistema risponde con una riga per 20:00, una per Parco Nord con link Google Maps e una per il meteo delle 20:00

#### Scenario: Stesso formato del sondaggio
- **WHEN** un utente invia `/allenamento oggi` dopo l'apertura del sondaggio
- **THEN** le righe di orario, luogo e meteo sono identiche a quelle del messaggio del sondaggio di oggi

#### Scenario: Data a due cifre
- **WHEN** un utente invia `/allenamento 02/12/26`
- **THEN** il sistema risponde per il 2 dicembre 2026

#### Scenario: Allenamento annullato
- **WHEN** un utente chiede un giorno il cui unico allenamento è stato annullato
- **THEN** il sistema mostra l'allenamento con l'indicazione "annullato" e senza meteo

#### Scenario: Nessun allenamento
- **WHEN** un utente chiede un giorno senza allenamenti
- **THEN** il sistema risponde "Nessun allenamento" con la data

#### Scenario: Data oltre il calendario già pianificato
- **WHEN** un utente chiede un giorno fra tre settimane, dentro la stagione, in cui cade una ricorrenza attiva
- **THEN** il sistema risponde con l'allenamento previsto da quella ricorrenza

#### Scenario: Data fuori stagione
- **WHEN** un utente chiede un giorno dopo la fine della stagione in cui cadrebbe una ricorrenza
- **THEN** il sistema risponde "Nessun allenamento"

### Requirement: Meteo dell'allenamento di un giorno
Il sistema SHALL rispondere a `/meteo [<giorno>]`, nel gruppo configurato e in chat privata, per qualsiasi utente. `<giorno>` accetta gli stessi formati di `/allenamento`; senza argomento vale `oggi`. Per ogni allenamento di quel giorno la risposta SHALL usare il formato unico dei messaggi sull'allenamento: orario, luogo e previsione per luogo e ora di inizio (condizione, temperatura e probabilità di pioggia), su righe diverse. Se il luogo non ha coordinate o la previsione non è disponibile, la riga del meteo SHALL dirlo. Un formato non valido SHALL ricevere l'elenco dei formati accettati.

#### Scenario: Meteo di oggi
- **WHEN** un utente invia `/meteo` in un giorno con allenamento alle 20:00 in un luogo con coordinate
- **THEN** il sistema risponde con orario, luogo e la previsione delle 20:00 per quelle coordinate, su tre righe

#### Scenario: Luogo senza posizione
- **WHEN** un utente chiede il meteo di un allenamento il cui luogo non ha coordinate
- **THEN** il sistema risponde che la previsione non è disponibile perché manca la posizione

#### Scenario: Servizio meteo non raggiungibile
- **WHEN** un utente invia `/meteo domani` e il servizio meteo non risponde
- **THEN** il sistema risponde con orario e luogo e "previsione non disponibile"

#### Scenario: Nessun allenamento
- **WHEN** un utente chiede il meteo di un giorno senza allenamenti
- **THEN** il sistema risponde "Nessun allenamento" con la data

#### Scenario: Formato non valido
- **WHEN** un utente invia `/meteo sabato`
- **THEN** il sistema risponde con l'elenco dei formati accettati
