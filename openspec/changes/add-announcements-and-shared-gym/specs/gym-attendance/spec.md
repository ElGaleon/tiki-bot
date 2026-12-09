# Spec Delta

## ADDED Requirements

### Requirement: Presenza condivisa con tag
Il sistema SHALL registrare la presenza anche per ogni giocatore taggato nella didascalia di una foto valida nel topic palestra, con `@username` o con menzione diretta. Valgono le regole del check-in da foto (una presenza al giorno, niente foto inoltrate), anche se l'autore è già presente. Tag a bot, all'autore o a utenti non conosciuti dal bot non aggiungono presenze.

#### Scenario: Foto con due compagni taggati
- **WHEN** un atleta invia nel topic palestra una foto con didascalia "allenamento con @mario e @luca" e Mario e Luca sono giocatori conosciuti
- **THEN** il sistema registra la presenza di oggi per l'autore, Mario e Luca, reagisce con 🔥 e risponde che la presenza è stata segnata anche per Mario e Luca

#### Scenario: Taggato già presente
- **WHEN** un atleta tagga un compagno che ha già la presenza palestra di oggi
- **THEN** il conteggio del compagno non aumenta e la risposta non lo elenca tra le nuove presenze

#### Scenario: Seconda foto dell'autore con tag
- **WHEN** un atleta che ha già la presenza di oggi invia un'altra foto taggando un compagno senza presenza
- **THEN** il sistema registra la presenza del compagno

#### Scenario: Tag non riconosciuto
- **WHEN** la didascalia tagga `@sconosciuto` e nessun giocatore conosciuto ha quello username
- **THEN** il sistema non registra presenze per quel tag e risponde che non riconosce `@sconosciuto`, chiedendo che scriva prima al bot o voti un sondaggio

#### Scenario: Foto inoltrata con tag
- **WHEN** un atleta inoltra nel topic palestra una foto con didascalia che tagga un compagno
- **THEN** il sistema non registra presenze per nessuno

#### Scenario: Tag in un altro topic
- **WHEN** un atleta invia nel topic generale una foto che tagga un compagno
- **THEN** il sistema non registra presenze in palestra
