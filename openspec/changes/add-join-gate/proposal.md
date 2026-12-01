# Proposal

## Why

Oggi chiunque abbia il link entra nel gruppo senza registrarsi, e il bot conosce solo il nome dell'account Telegram. I coach vogliono che nel gruppo entri solo chi ha dato nome, cognome e data di nascita.

## What Changes

- Il gruppo usa un link d'invito con approvazione admin. Il bot gestisce le richieste di accesso:
  - utente già registrato: richiesta approvata subito;
  - utente non registrato: il bot gli scrive in privato con il bottone per registrarsi; la richiesta resta in attesa.
- Quando un utente completa `/registrami`, il bot approva la sua richiesta di accesso in sospeso, se c'è.
- I membri già nel gruppo non cambiano, anche se non registrati.

## Capabilities

### New Capabilities
- Nessuna.

### Modified Capabilities
- `team-roster`: nuovo requisito sull'accesso al gruppo subordinato alla registrazione.

## Impact

- Codice: `features/roster/handlers.py` (nuovo handler richieste di accesso, approvazione dopo la registrazione); README (setup).
- Nessuna migrazione: il bot non salva le richieste.
- Setup manuale: link d'invito con "Richiedi approvazione admin"; il bot admin con il permesso di invitare utenti.
- Fuori scope: restrizioni ai membri già presenti, rifiuto automatico delle richieste vecchie.
