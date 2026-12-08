# Design

## Context

- Il messaggio delle 07:00 (`field_attendance/jobs.py:publish_poll`) mette orario, luogo e meteo su righe diverse. `/allenamento` (`schedule/handlers.py:format_lookup`) e `/meteo` (`weather/handlers.py:weather_text`) mettono orario e luogo sulla stessa riga separati da "·", e `/allenamento` non ha meteo. L'avviso di variazione usa un'altra etichetta ancora. Le righe sono costruite in quattro posti diversi.
- `stats/service.py:compute` calcola `field_held` contando solo gli allenamenti dal `joined_on` del giocatore, ma `field_present` conta tutte le presenze nel periodo. Una correzione admin su un allenamento prima di `joined_on` porta presenze > denominatore: è la causa delle percentuali sopra il 100%. La palestra usa `joined_on` come `since` in `gym.weekly_percentage`.
- `Season` (una riga, id=1) limita solo la pianificazione delle ricorrenze. Le statistiche non la leggono; il sito la usa solo come scorciatoia di periodo. `/stagione` usa `parse_date`, che accetta solo `GG/MM/AAAA`, mentre `/allenamento` accetta anche `GG/MM/AA`. Un errore dà solo "Uso: ..." senza dire quale data è sbagliata.
- `Player` non distingue lo staff. Gli admin del gruppo (coach e capitani) sono riconosciuti da `AdminCache`.

## Goals / Non-Goals

**Goals:**
- Un solo punto che costruisce le righe orario/luogo/meteo di un allenamento.
- Flag `staff` sul giocatore, chiesto in registrazione, che esclude dalle statistiche ma non dal voto.
- Percentuali campo e palestra con denominatore uguale per tutti, mai sopra il 100%.
- La stagione delimita anche il conteggio; date di stagione inseribili in entrambi i formati.

**Non-Goals:**
- Ruoli diversi nello staff, permessi per ruolo.
- Storico di più stagioni.
- Risultati del sondaggio pubblicati nel gruppo.

## Decisions

1. **Formattatore unico in `core/training_text.py`.** Una funzione pura `training_lines(start, end, place_name, lat, lon, weather: str | None, cancelled=False) -> list[str]` restituisce `["🕗 …", "📍 <link>", "<meteo>"]`. Il meteo arriva già testuale: il chiamante usa un helper asincrono in `weather/service.py` (`forecast_text(http, day, start, lat, lon) -> str`) che restituisce la previsione, `NO_COORDS` o `UNAVAILABLE`. `forecast_line` di `field_attendance/jobs.py` si appoggia allo stesso helper. Per un allenamento annullato le righe sono barrate e il meteo è sostituito da "❌ annullato". Alternativa scartata: un metodo sul modello `TrainingSession`; non funziona per i `Planned` di `/allenamento` e mescola presentazione e DB.
   - Il titolo resta specifico del messaggio ("Allenamento di oggi", "Allenamento <giorno> <data>", "Meteo allenamento …", "⚠️ Variazione"), le righe sotto sono identiche.
   - `/allenamento` e `/meteo` diventano la stessa funzione di testo con titolo diverso; con più allenamenti nello stesso giorno, i blocchi sono separati da una riga vuota.

2. **`Player.staff: bool`**, `server_default="0"`, migrazione Alembic nuova. Nuovo stato `STAFF` nella conversazione di registrazione dopo `BIRTH`: messaggio con due pulsanti (`rs:1` / `rs:0`); il salvataggio avviene alla risposta, così il flusso resta tutto in un'unica transazione finale. Un testo in quello stato ripete la domanda. In `/giocatori` un quarto pulsante "Staff: sì/no" inverte il flag subito (`rt:<player_id>`), senza passare dallo stato `EDIT_VALUE`.
   - Gli admin non diventano staff automaticamente: tra gli admin ci sono i capitani, che giocano.

3. **Staff fuori dalle statistiche nel servizio, non nei chiamanti.** `roster.list_players` resta com'è (serve alle correzioni admin, dove anche lo staff va corretto). Nuovo `roster.athletes(session)` = giocatori con `staff` falso. `stats.compute`, `field_presence_dates` (filtro su `Player.staff`) e `attendance_sheet` usano solo atleti. `field_attendance.service.non_voters` esclude lo staff, quindi anche il ping.

4. **Denominatore comune.** In `compute`, `field_held = len(held)` per tutti. Il filtro "giocatore elencato solo se `joined_on <= end`" resta, perché è solo chi mostrare. `gym.weekly_percentage` perde il parametro `since` (le settimane sono quelle del periodo); `counted_weeks` idem. `player_history` usa il periodo intero, non più `max(start, joined_on)`.

5. **Periodo conteggiato = periodo ∩ stagione.** Nuova funzione pura `schedule.service.counting_period(season, start, end) -> tuple[date, date] | None`. `compute` non la chiama: la chiamano i punti d'ingresso (`/classifica`, `/stats`, job mensile, sito) che poi passano a `compute` il periodo già ristretto e lo mostrano nel report. Così `compute` resta una funzione su un intervallo e i test esistenti non cambiano significato. `None` → messaggio "Periodo fuori stagione" (il job mensile non pubblica nulla).

6. **Parsing date unificato.** Nuovo `core/timeutil.parse_day(text)` che accetta `GG/MM/AAAA` e `GG/MM/AA`; il ciclo sui formati oggi dentro `schedule.service.parse_lookup_day` si sposta lì e `parse_lookup_day` lo chiama. `/stagione` e `/stats` usano `parse_day`. `/stagione` risponde con l'errore specifico ("Data di inizio non valida" / "Data di fine non valida") più l'uso; la conferma aggiunge "Le presenze si contano dal … al …". Il comando resta in una riga (niente conversazione guidata): due argomenti bastano.
   - `parse_date` resta solo `GG/MM/AAAA`: serve alla data di nascita, dove `AA` sarebbe ambiguo (`01/01/30`), e alle date degli allenamenti extra.

7. **`/sondaggio`.** Handler privato in `field_attendance/handlers.py`. Accesso: admin del gruppo oppure giocatore con `staff` vero. Nuovo helper `core/admin.require_private_staff`. Il servizio `poll_results(session, session_id) -> (presenti, assenti, non_votanti)` legge `FieldAttendance` (che contiene già le correzioni admin) e `non_voters`. Mostra tutti i sondaggi aperti, con le righe del formattatore unico sopra i nomi. Il comando va nel menu privato.

## Risks / Trade-offs

- [Chi entra a metà periodo parte con percentuale più bassa] → scelta esplicita dell'utente: la classifica ordina comunque per numero assoluto, e le premiazioni usano il numero assoluto.
- [Restringere alla stagione cambia i numeri storici del sito] → senza stagione impostata nulla cambia; con stagione, i numeri fuori stagione erano proprio quelli da non contare.
- [`/allenamento` ora chiama Open-Meteo] → una chiamata per allenamento; il servizio ha timeout e su errore la riga dice "previsione non disponibile", la risposta parte comunque.
- [Staff segnato per errore sparisce dalla classifica] → le presenze restano salvate; un admin corregge il flag da `/giocatori` e i numeri tornano.
- [Migrazione] → colonna con default falso, nessun dato da convertire; rollback = drop della colonna.
