# Spec Delta

## Purpose

Permette al creatore del bot di pubblicare annunci alla squadra (novità del bot o altro) tramite il bot, con anteprima prima della pubblicazione.

## ADDED Requirements

### Requirement: Annuncio dal creatore del bot
Il sistema SHALL offrire il comando `/annuncio` in chat privata solo all'utente Telegram configurato come creatore del bot. Il sistema SHALL chiedere il testo dell'annuncio, mostrare un'anteprima con i pulsanti Pubblica e Annulla e, alla conferma, pubblicare l'annuncio nel topic generale del gruppo mantenendo la formattazione del testo inviato (grassetto, corsivo, link). Il sistema SHALL ricontrollare che chi preme Pubblica sia il creatore.

#### Scenario: Annuncio pubblicato
- **WHEN** il creatore invia `/annuncio` in privato, scrive "Novità: ora c'è /mie_stats" e preme Pubblica
- **THEN** il bot pubblica il testo nel topic generale e conferma in privato che l'annuncio è stato pubblicato

#### Scenario: Annuncio annullato
- **WHEN** il creatore preme Annulla sull'anteprima
- **THEN** il bot non pubblica nulla e conferma l'annullamento

#### Scenario: Utente non autorizzato
- **WHEN** un utente diverso dal creatore, anche admin del gruppo, invia `/annuncio`
- **THEN** il bot risponde che il comando è riservato e non chiede il testo

#### Scenario: Comando nel gruppo
- **WHEN** qualcuno invia `/annuncio` nel gruppo
- **THEN** il bot non risponde

#### Scenario: Creatore non configurato
- **WHEN** l'id del creatore non è configurato
- **THEN** il comando `/annuncio` risponde come riservato a chiunque lo invii

#### Scenario: Topic generale non configurato
- **WHEN** il creatore conferma ma il topic generale non è stato impostato
- **THEN** il bot non pubblica e risponde di impostare il topic con `/imposta_topic generale`
