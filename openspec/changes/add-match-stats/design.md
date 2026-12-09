# Design

## Context

- Motivazione e perimetro: vedi `proposal.md`. Requisiti: `specs/match-stats/spec.md`.
- Il file attuale è un export di Google Sheets. Fogli rilevanti:
  - `All_<ddmmyy>`: allenamento. Righe = giocatori (colonna A), colonne B.. = punti 1..N, cella = codici separati da virgola (`"E,A"`). Nessuna informazione su chi era in linea. Righe `PULL` e `HANG-TIME (s)` sotto i giocatori.
  - `<Torneo>_<Avversario>` (`SerieA_`, `SummerI_`, `SpringI_`) e `Amichevole_<Avversario>`: colonna B = linea A/D del giocatore, colonna D = nome, poi coppie di colonne per punto: `TRUE/FALSE` in linea + codici. Righe `PULL` (nome) e `HANG-TIME (s)`, cella booleana prima di `✅Fine Partita` = partita finita.
  - `Legenda`, `Stats`, `Roster`: non si importano (`Stats` è derivato, `Roster` è già coperto dalle presenze del bot).
- Pesi e codici attuali: vedi spec, requisito "Codici degli eventi".
- I giocatori oggi sono tutti nel gruppo Telegram, quindi tutti `Player`. Nomi nel foglio: "Cognome Nome", a volte con suffisso " (E)".
- `stats/service.py` e `dashboard/data.py` hanno già periodo stagione, `counting_period` e la struttura a pagine con `st.radio`.

## Goals / Non-Goals

**Goals:**
- Un modello che regge sia i dati storici (allenamenti senza linee) sia l'inserimento live della change successiva.
- Statistiche calcolate con query, mai salvate.

**Non-Goals:**
- Statistiche di squadra avanzate (efficienza di linea, break, hold), possibili dopo sullo stesso modello.
- Modifica delle partite dal sito.

## Decisions

### Modello dati (feature `matches`)
```
matches         id, kind ('training'|'tournament'|'friendly'), date, tournament?, opponent?,
                finished, source_key? (unique, nome del foglio per l'import), created_at
match_points    id, match_id FK cascade, number, line ('O'|'D')?, puller_id? FK players,
                hang_time? (float s)          UNIQUE(match_id, number)
point_players   point_id FK cascade, player_id FK cascade   PK(point_id, player_id)
match_players   match_id FK cascade, player_id FK cascade   PK(match_id, player_id)
point_events    id, point_id FK cascade, player_id FK cascade, code (String(2))
```
- `point_events` con `id` proprio, non PK composta: lo stesso codice può ripetersi nello stesso punto (`D,S,S`).
- `match_players` sono i presenti alla partita. Nel foglio `Stats` le medie dividono per le presenze all'allenamento (colonna `PRIORITÀ` = `SUBTOTAL(103, …)`, cioè riga non nascosta), non per le partite con eventi: chi è presente senza eventi abbassa la media.
- `line` e `point_players` facoltativi: gli allenamenti storici non li hanno. Il pull fuori resta l'evento `F` del puller, come nel foglio, non un campo.
- Nessun legame con `TrainingSession`: le date bastano per filtrare per periodo; un legame servirebbe solo per precompilare la linea, che spetta alla change dell'app.
- Alternativa scartata: una riga per giocatore e punto con colonne per codice. Più compatta ma rende rigido l'elenco dei codici e scomodo l'evento ripetuto.

### Codici e pesi
- `config.py`: `EVENT_WEIGHTS: dict[str, int] = {"M": 1, "A": 1, "D": 2, "S": 1, "F": 0, "ES": -1, "R": -1, "E": -2, "EG": -4}`. Sono regole fisse, non env var. Validazione di ogni codice contro questo dizionario.

### Calcolo
- `matches/service.py::player_game_stats(session, start, end, kinds)` → una riga per giocatore: partite giocate (presenti, in linea o con eventi: lo stesso denominatore delle medie del foglio `Stats`), punti giocati (`point_players`), conteggio per codice (`GROUP BY player_id, code`), `plus`, `minus`, `plus_minus`, medie per partita, media `hang_time` dei suoi pull. Staff escluso, come in `/stats`.
- `score(match)` deriva il punteggio dagli eventi `M` (requisito "Punteggio della partita").
- Nel foglio gli allenamenti non hanno linee, quindi "punti giocati" vale solo dove le linee esistono; per gli allenamenti la colonna resta vuota invece di zero.

### Import
- Comando admin `/importa_partite` in privato: il bot chiede il file e accetta un documento `.xlsx` (stesso schema di `gym_plan`: conversazione con timeout). Scarica in memoria, `openpyxl.load_workbook(BytesIO, read_only=True, data_only=True)`: servono solo i valori, non le formule.
- Parser puro `matches/importer.py::parse_workbook(wb) -> list[ParsedMatch]` testabile senza DB, poi `service.replace_imported(session, parsed, players)` in una transazione: per ogni foglio cancella la partita con lo stesso `source_key` e la ricrea.
- Tipo dal prefisso: `All` = allenamento (data `ddmmyy` dal nome), `Amichevole` = amichevole, ogni altro prefisso = torneo con quel nome; il suffisso è l'avversario (`PUC(2)` → "PUC"). Data stimata come da spec.
- Linea del punto nei fogli partita: `D` se la riga `PULL` ha un nome (abbiamo pullato noi), altrimenti `O`; senza riga `PULL` la linea resta sconosciuta. Negli allenamenti è sempre sconosciuta.
- Punti: esiste un punto se ha almeno un giocatore in linea, un codice, un puller o un tempo; i punti esistenti si numerano da 1 senza buchi. Un foglio senza punti né presenti si salta e si conta come vuoto; uno con presenti e senza punti si importa, perché le presenze contano nelle medie come nel foglio.
- Presenti: allenamento = righe con `PRIORITÀ` = 1 (valore in cache del foglio); partita = righe con la colonna A/D valorizzata. Senza colonna `PRIORITÀ` i presenti restano vuoti e contano solo linea ed eventi.
- Associazione nomi: si normalizza (minuscolo, senza accenti, senza " (E)", spazi compattati) "Cognome Nome" del foglio e `last_name first_name` del `Player`; nessun fuzzy matching, così l'avviso è prevedibile.
- Risposta: partite importate per tipo, poi avvisi (nomi non riconosciuti con eventi saltati, date stimate, codici sconosciuti saltati).
- Alternativa scartata: script CLI sul VPS. Il comando nel bot non richiede accesso SSH ed è ripetibile finché il foglio resta in uso.

### /mie_stats
- `stats/handlers.py::my_stats` aggiunge un blocco "🎯 Gioco" sotto quello attuale, stesso periodo, tutti i tipi.

### Sito
- `dashboard/`: nuova voce "Partite" nel `st.radio` "Pagina". Filtri: periodo (stessi tre del sito, ma senza il taglio sulla stagione: lo storico del foglio è precedente al bot), `st.multiselect` "Tipo partita". Classifica con `st.dataframe` (ordinabile da sé), poi `st.selectbox` "Partita" per il dettaglio: punteggio nell'etichetta, griglia giocatori × punti con i codici e tabella dei punti (linea, segnato, pull, tempo), entrambe con `st.dataframe`, che non interpreta HTML nei nomi.
- Funzioni pure in `dashboard/data.py` come le esistenti, testate senza Streamlit.

## Risks / Trade-offs

- [Nomi nel foglio diversi da quelli registrati] → avvisi espliciti, import ripetibile dopo aver corretto il foglio o la registrazione.
- [Date stimate dei tornei] → segnalate negli avvisi; la correzione arriva con l'app di inserimento.
- [`data_only=True` legge i valori in cache del file] → servono solo celle inserite a mano (codici, booleani, nomi, tempi), che non sono formule.
- [Formati del foglio cambiati nel tempo] → il parser riconosce le righe `PULL`/`HANG-TIME (s)` per etichetta, non per numero di riga; un foglio che non riconosce finisce negli avvisi e non blocca gli altri.

## Migration Plan

1. Deploy con migrazione Alembic (solo tabelle nuove, rollback = `alembic downgrade -1`).
2. L'admin esporta il Google Sheet in `.xlsx` e lo manda con `/importa_partite`; ripete quando serve finché il foglio è in uso.
