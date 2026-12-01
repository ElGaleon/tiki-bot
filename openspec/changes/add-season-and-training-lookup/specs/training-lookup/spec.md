# Spec Delta

## Purpose

Permette a chiunque nel gruppo o in privata di chiedere al bot se c'è allenamento in un certo giorno, con orario, luogo e posizione.

## ADDED Requirements

### Requirement: Consultazione dell'allenamento di un giorno
Il sistema SHALL rispondere a `/allenamento <giorno>`, nel gruppo configurato e in chat privata, per qualsiasi utente. `<giorno>` SHALL essere `oggi`, `domani`, `GG/MM/AA` o `GG/MM/AAAA`, con date in Europe/Rome. La risposta SHALL elencare gli allenamenti di quel giorno in ordine di orario, ciascuno con orario, luogo, link a Google Maps se sono note le coordinate, e l'indicazione "annullato" se annullato.

#### Scenario: Allenamento oggi
- **WHEN** un utente invia `/allenamento oggi` in un giorno con allenamento alle 20:00 al Parco Nord con coordinate
- **THEN** il sistema risponde con 20:00, Parco Nord e un link Google Maps a quelle coordinate

#### Scenario: Data a due cifre
- **WHEN** un utente invia `/allenamento 02/12/26`
- **THEN** il sistema risponde per il 2 dicembre 2026

#### Scenario: Allenamento annullato
- **WHEN** un utente chiede un giorno il cui unico allenamento è stato annullato
- **THEN** il sistema mostra l'allenamento con l'indicazione "annullato"

#### Scenario: Nessun allenamento
- **WHEN** un utente chiede un giorno senza allenamenti
- **THEN** il sistema risponde "Nessun allenamento" con la data

#### Scenario: Data oltre il calendario già pianificato
- **WHEN** un utente chiede un giorno fra tre settimane, dentro la stagione, in cui cade una ricorrenza attiva
- **THEN** il sistema risponde con l'allenamento previsto da quella ricorrenza

#### Scenario: Data fuori stagione
- **WHEN** un utente chiede un giorno dopo la fine della stagione in cui cadrebbe una ricorrenza
- **THEN** il sistema risponde "Nessun allenamento"

### Requirement: Formato non valido
Il sistema SHALL rispondere a `/allenamento` senza argomenti, con un argomento diverso dai quattro formati o con una data inesistente, mostrando l'elenco dei formati accettati: `/allenamento oggi`, `/allenamento domani`, `/allenamento dd/mm/yy`, `/allenamento dd/mm/yyyy`.

#### Scenario: Senza argomenti
- **WHEN** un utente invia `/allenamento`
- **THEN** il sistema risponde con l'elenco dei quattro formati

#### Scenario: Data inesistente
- **WHEN** un utente invia `/allenamento 31/02/2027`
- **THEN** il sistema risponde con l'elenco dei quattro formati

#### Scenario: Testo libero
- **WHEN** un utente invia `/allenamento sabato`
- **THEN** il sistema risponde con l'elenco dei quattro formati

### Requirement: Meteo dell'allenamento di un giorno
Il sistema SHALL rispondere a `/meteo [<giorno>]`, nel gruppo configurato e in chat privata, per qualsiasi utente. `<giorno>` accetta gli stessi formati di `/allenamento`; senza argomento vale `oggi`. Per ogni allenamento di quel giorno la risposta SHALL riportare orario, luogo e la previsione per luogo e ora di inizio: condizione, temperatura e probabilità di pioggia. Se il luogo non ha coordinate o la previsione non è disponibile, la risposta SHALL dirlo per quell'allenamento. Un formato non valido SHALL ricevere l'elenco dei formati accettati.

#### Scenario: Meteo di oggi
- **WHEN** un utente invia `/meteo` in un giorno con allenamento alle 20:00 in un luogo con coordinate
- **THEN** il sistema risponde con orario, luogo e la previsione delle 20:00 per quelle coordinate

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

### Requirement: Menu dei comandi
Il sistema SHALL pubblicare all'avvio il menu dei comandi di Telegram: nelle chat private tutti i comandi, compresi quelli riservati ai coach, segnati con "Coach:"; nei gruppi i comandi utilizzabili nel gruppo. I comandi riservati SHALL comunque verificare che chi li usa sia admin.

#### Scenario: Menu in chat privata
- **WHEN** il bot si avvia
- **THEN** il menu delle chat private contiene `/meteo`, `/allenamento` e i comandi coach come `/presenze` e `/ricorrenti`

#### Scenario: Menu nel gruppo
- **WHEN** il bot si avvia
- **THEN** il menu dei gruppi contiene `/meteo` e `/imposta_topic` e non contiene i comandi solo privati come `/presenze`
