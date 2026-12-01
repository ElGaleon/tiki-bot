# Spec Delta

## Purpose

Organizza i passaggi in auto verso gli allenamenti in campo: chi guida offre i posti, gli altri salgono a bordo, e un unico messaggio nel topic passaggi mostra sempre la situazione aggiornata.

## ADDED Requirements

### Requirement: Messaggio passaggi alle 07:00
Il sistema SHALL inviare alle 07:00 Europe/Rome, nel topic passaggi, un messaggio per ogni allenamento non annullato del giorno, con orario, luogo, elenco delle auto ordinate per orario di partenza e pulsanti per offrire un passaggio e salire in un'auto. Se il topic passaggi non è associato, il sistema SHALL saltare l'invio e registrare un avviso nei log.

#### Scenario: Giorno con allenamento
- **WHEN** sono le 07:00 di un giorno con allenamento alle 20:00
- **THEN** il topic passaggi riceve il messaggio per quell'allenamento, con il pulsante "🚗 Offro passaggio" e nessuna auto

#### Scenario: Ordine delle auto
- **WHEN** ci sono un'auto che parte alle 18:30 e una che parte alle 18:00
- **THEN** il messaggio mostra prima l'auto delle 18:00 e poi quella delle 18:30

#### Scenario: Riavvio prima dell'allenamento
- **WHEN** il bot si riavvia alle 10:00 e il messaggio passaggi di oggi non è mai stato inviato
- **THEN** il sistema lo invia all'avvio

#### Scenario: Allenamento extra creato in giornata
- **WHEN** un admin crea alle 11:00 un allenamento extra per oggi alle 19:00
- **THEN** il sistema invia subito il messaggio passaggi per quell'allenamento

### Requirement: Offerta di un passaggio
Il sistema SHALL permettere a un giocatore registrato di offrire un passaggio per un allenamento indicando, tutti obbligatori: posti liberi (da 1 a 8), punto di partenza (testo da 1 a 100 caratteri) e orario di partenza (HH:MM, precedente all'orario di inizio). La raccolta SHALL avvenire in chat privata. Un giocatore SHALL avere al massimo un'offerta per allenamento; una nuova offerta sostituisce i dati della precedente, mantiene i passeggeri e non accetta meno posti di quelli già occupati.

#### Scenario: Offerta completa
- **WHEN** un giocatore preme "🚗 Offro passaggio", sceglie 3 posti, scrive "Piazza Roma" e "18:15" per un allenamento alle 19:00
- **THEN** il messaggio passaggi mostra la sua auto con 3 posti liberi, partenza da Piazza Roma alle 18:15

#### Scenario: Orario non valido
- **WHEN** un giocatore scrive "18.75" come orario di partenza
- **THEN** il sistema rifiuta il valore, spiega il formato HH:MM e chiede di nuovo l'orario

#### Scenario: Orario dopo l'inizio
- **WHEN** un giocatore scrive "19:30" come orario di partenza per un allenamento alle 19:00
- **THEN** il sistema rifiuta il valore e chiede un orario precedente alle 19:00

#### Scenario: Punto di partenza mancante
- **WHEN** un giocatore invia un punto di partenza vuoto o più lungo di 100 caratteri
- **THEN** il sistema rifiuta il valore e chiede di nuovo il punto di partenza

#### Scenario: Giocatore non registrato
- **WHEN** un giocatore non registrato preme "🚗 Offro passaggio"
- **THEN** il sistema non crea l'offerta e lo invita a registrarsi con `/registrami`

#### Scenario: Offerta già presente in auto altrui
- **WHEN** un giocatore che è passeggero in un'altra auto offre un passaggio
- **THEN** il sistema lo toglie dall'altra auto e crea la sua offerta

### Requirement: Salire e scendere da un'auto
Il sistema SHALL permettere a un giocatore registrato di salire in un'auto con posti liberi premendo il suo pulsante, e di scendere premendolo di nuovo. Un giocatore SHALL stare in al massimo un'auto per allenamento e non SHALL salire nella propria. I posti liberi SHALL essere i posti offerti meno i passeggeri a bordo.

#### Scenario: Posto disponibile
- **WHEN** un giocatore preme il pulsante di un'auto con 2 posti liberi
- **THEN** il giocatore risulta a bordo e l'auto mostra 1 posto libero

#### Scenario: Auto piena
- **WHEN** un giocatore preme il pulsante di un'auto senza posti liberi
- **THEN** il sistema non lo aggiunge e gli mostra l'avviso "Auto piena"

#### Scenario: Già in un'altra auto
- **WHEN** un giocatore già a bordo di un'auto preme il pulsante di un'altra auto
- **THEN** il sistema non lo sposta e gli mostra l'avviso "Sei già in un'altra auto"

#### Scenario: Scendere
- **WHEN** un passeggero preme di nuovo il pulsante della sua auto
- **THEN** il giocatore non risulta più a bordo e il posto torna libero

#### Scenario: Ultimo posto conteso
- **WHEN** due giocatori premono quasi insieme il pulsante di un'auto con 1 posto libero
- **THEN** solo uno dei due risulta a bordo e l'altro riceve l'avviso "Auto piena"

### Requirement: Ritiro dell'offerta
Il sistema SHALL permettere solo al guidatore di ritirare la propria offerta. Al ritiro il sistema SHALL togliere l'auto dal messaggio e menzionare i passeggeri che erano a bordo nel topic passaggi.

#### Scenario: Guidatore ritira con passeggeri
- **WHEN** il guidatore ritira un'offerta con 2 passeggeri a bordo
- **THEN** l'auto sparisce dal messaggio e il topic passaggi riceve un avviso che menziona i 2 passeggeri

#### Scenario: Altro giocatore tenta il ritiro
- **WHEN** un giocatore preme "❌ Ritiro offerta" senza avere un'offerta per quell'allenamento
- **THEN** il sistema non cambia nulla e gli mostra l'avviso "Non hai offerte da ritirare"

### Requirement: Assenza libera il posto
Quando la presenza registrata di un giocatore per un allenamento diventa assente, per voto al sondaggio o per correzione di un admin, il sistema SHALL toglierlo dall'auto in cui è passeggero. Se il giocatore è un guidatore, il sistema SHALL ritirare la sua offerta come nel requisito "Ritiro dell'offerta".

#### Scenario: Passeggero vota Assente
- **WHEN** un passeggero vota "❌ Assente" al sondaggio del campo
- **THEN** il giocatore non risulta più a bordo e il posto torna libero

#### Scenario: Guidatore vota Assente
- **WHEN** un guidatore con passeggeri vota "❌ Assente"
- **THEN** la sua offerta viene ritirata e i passeggeri vengono menzionati nel topic passaggi

#### Scenario: Voto ritirato
- **WHEN** un passeggero ritira il voto al sondaggio
- **THEN** il giocatore resta a bordo

### Requirement: Annullamento dell'allenamento
Quando un allenamento viene annullato, il sistema SHALL cancellare tutte le offerte e i passaggi di quell'allenamento e aggiornare il messaggio passaggi indicando l'annullamento, senza pulsanti.

#### Scenario: Annullamento con auto offerte
- **WHEN** un admin annulla un allenamento che ha 2 auto offerte
- **THEN** il messaggio passaggi dice che l'allenamento è annullato e non ha più pulsanti

### Requirement: Chiusura all'inizio dell'allenamento
Il sistema SHALL accettare offerte, ritiri e passaggi solo prima dell'orario di inizio dell'allenamento. All'orario di inizio il sistema SHALL togliere i pulsanti dal messaggio lasciando visibile l'elenco finale delle auto.

#### Scenario: Pulsante premuto dopo l'inizio
- **WHEN** un giocatore preme un pulsante del messaggio passaggi dopo l'orario di inizio
- **THEN** il sistema non cambia nulla e gli mostra l'avviso "Passaggi chiusi"

#### Scenario: Orario di inizio
- **WHEN** arriva l'orario di inizio di un allenamento con 1 auto offerta
- **THEN** il messaggio passaggi mostra l'auto e i passeggeri e non ha più pulsanti
