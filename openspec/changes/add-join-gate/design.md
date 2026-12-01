# Design

## Context

- `__main__.py` riceve già tutti i tipi di update (`Update.ALL_TYPES`), quindi anche `chat_join_request`.
- `chat_guard` filtra per `effective_chat`, che per una richiesta di accesso è il gruppo: le richieste di altri gruppi sono già ignorate.
- La registrazione è la conversazione privata di `roster/handlers.py`, avviabile con `/start registrami`.

## Decisions

- **Niente tabella per le richieste.** Dopo ogni registrazione riuscita il bot chiama `approveChatJoinRequest`; se non c'è una richiesta in sospeso Telegram risponde con un errore, che viene ignorato. Funziona anche dopo un riavvio, senza stato da tenere allineato.
- **Messaggio privato con bottone deep link** (`?start=registrami`) invece di avviare la conversazione dalla richiesta: la `ConversationHandler` è legata alla chat privata, e la richiesta arriva dalla chat del gruppo. Il bottone riusa il flusso esistente.
- Il messaggio usa `user_chat_id` della richiesta: Telegram lo permette per 5 minuti, abbastanza per un messaggio subito.
- Se il messaggio privato fallisce, il bot lo registra nel log; la richiesta resta visibile agli admin, che possono approvarla a mano.

## Risks / Trade-offs

- [L'utente ignora il messaggio] → La richiesta resta in sospeso; può aprire il bot e usare `/registrami` quando vuole, l'approvazione avviene comunque.
- [Link d'invito vecchi senza approvazione] → Vanno revocati a mano, altrimenti si entra senza registrazione.
