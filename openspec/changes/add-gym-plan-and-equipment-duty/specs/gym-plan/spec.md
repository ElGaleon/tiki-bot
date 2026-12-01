# Spec Delta

## ADDED Requirements

### Requirement: Caricamento della scheda palestra
Il sistema SHALL permettere agli admin, in chat privata con `/scheda_aggiungi`, di inviare un file PDF o XLSX che diventa la scheda palestra corrente. Un file di altro formato SHALL essere rifiutato e il sistema SHALL chiedere di nuovo il file. Un utente non admin SHALL ricevere il rifiuto standard.

#### Scenario: Admin carica un PDF
- **WHEN** un admin usa `/scheda_aggiungi` e invia `scheda.pdf`
- **THEN** il sistema conferma e `scheda.pdf` diventa la scheda corrente

#### Scenario: Formato non valido
- **WHEN** un admin usa `/scheda_aggiungi` e invia `foto.jpg`
- **THEN** il sistema rifiuta il file, chiede un PDF o XLSX e non cambia la scheda corrente

#### Scenario: Non admin
- **WHEN** un giocatore non admin usa `/scheda_aggiungi`
- **THEN** il sistema risponde che il comando è riservato a coach e capitani

### Requirement: Consultazione della scheda palestra
Il sistema SHALL inviare con `/scheda`, a chiunque e in qualsiasi chat ammessa, l'ultima scheda caricata. Se non è mai stata caricata una scheda, il sistema SHALL dirlo.

#### Scenario: Scheda aggiornata
- **WHEN** un admin ha caricato `vecchia.pdf` e poi `nuova.xlsx`, e un giocatore usa `/scheda`
- **THEN** il sistema invia `nuova.xlsx`

#### Scenario: Nessuna scheda
- **WHEN** un giocatore usa `/scheda` e nessuna scheda è stata caricata
- **THEN** il sistema risponde che non c'è ancora una scheda
