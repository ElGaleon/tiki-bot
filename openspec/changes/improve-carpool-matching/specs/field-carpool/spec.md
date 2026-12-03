# Spec Delta

## ADDED Requirements

### Requirement: Doccia dopo l'allenamento
L'offerta di un passaggio SHALL indicare, con due pulsanti dopo la scelta dei posti, se il guidatore fa la doccia dopo l'allenamento. Il messaggio passaggi SHALL mostrarlo per ogni auto.

#### Scenario: Guidatore che fa la doccia
- **WHEN** un giocatore offre un passaggio e sceglie "🚿 Sì, doccia"
- **THEN** la sua auto nel messaggio passaggi riporta "🚿 doccia dopo"

#### Scenario: Guidatore senza doccia
- **WHEN** un giocatore offre un passaggio e sceglie "No, niente doccia"
- **THEN** la sua auto nel messaggio passaggi riporta "niente doccia"

### Requirement: Richiesta di passaggio
Il sistema SHALL permettere a un giocatore registrato senza auto di chiedere un passaggio con il pulsante "🙏 Cerco passaggio", indicando in chat privata il punto di partenza (testo da 1 a 100 caratteri). Il messaggio passaggi SHALL elencare chi cerca un passaggio e da dove. Un giocatore SHALL avere al massimo una richiesta per allenamento; una nuova richiesta ne aggiorna il punto di partenza. Chi guida o è già a bordo non SHALL poter chiedere un passaggio.

#### Scenario: Richiesta completa
- **WHEN** un giocatore preme "🙏 Cerco passaggio" e scrive "Stazione"
- **THEN** il messaggio passaggi lo elenca tra chi cerca passaggio, da Stazione

#### Scenario: Punto di partenza non valido
- **WHEN** un giocatore scrive un punto di partenza più lungo di 100 caratteri
- **THEN** il sistema rifiuta il valore e chiede di nuovo il punto di partenza

#### Scenario: Già a bordo
- **WHEN** un passeggero già a bordo di un'auto chiede un passaggio
- **THEN** il sistema non crea la richiesta e gli dice che è già a bordo

### Requirement: Fine della richiesta
Il sistema SHALL togliere la richiesta di passaggio quando il giocatore sale in un'auto, offre un passaggio, risulta assente o l'allenamento viene annullato.

#### Scenario: Sale in un'auto
- **WHEN** un giocatore che cerca passaggio sale in un'auto
- **THEN** il giocatore non compare più tra chi cerca passaggio

#### Scenario: Offre un passaggio
- **WHEN** un giocatore che cerca passaggio offre un passaggio
- **THEN** il giocatore non compare più tra chi cerca passaggio

#### Scenario: Richiedente assente
- **WHEN** un giocatore che cerca passaggio vota "❌ Assente"
- **THEN** il giocatore non compare più tra chi cerca passaggio

## MODIFIED Requirements

### Requirement: Ritiro dell'offerta
Il sistema SHALL permettere solo al guidatore di ritirare la propria offerta, e solo a chi ha chiesto un passaggio di ritirare la propria richiesta, con il pulsante "❌ Ritiro offerta o richiesta". Al ritiro dell'offerta il sistema SHALL togliere l'auto dal messaggio e menzionare i passeggeri che erano a bordo nel topic passaggi. Al ritiro della richiesta il sistema SHALL togliere il giocatore dall'elenco di chi cerca passaggio.

#### Scenario: Guidatore ritira con passeggeri
- **WHEN** il guidatore ritira un'offerta con 2 passeggeri a bordo
- **THEN** l'auto sparisce dal messaggio e il topic passaggi riceve un avviso che menziona i 2 passeggeri

#### Scenario: Ritiro della richiesta
- **WHEN** un giocatore che cerca passaggio preme "❌ Ritiro offerta o richiesta"
- **THEN** il giocatore non compare più tra chi cerca passaggio

#### Scenario: Altro giocatore tenta il ritiro
- **WHEN** un giocatore preme "❌ Ritiro offerta o richiesta" senza avere offerte né richieste per quell'allenamento
- **THEN** il sistema non cambia nulla e gli mostra l'avviso "Non hai offerte né richieste da ritirare"
