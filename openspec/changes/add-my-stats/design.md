# Design

## Context

- `stats/service.py::compute` dà già, per periodo, presenze campo su allenamenti tenuti e check-in palestra con percentuale obiettivo (settimane ISO, massimo 100%). Esclude lo staff e applica le regole del campo (non votanti assenti, correzioni admin).
- `schedule.counting_period` limita un periodo alla stagione; `dashboard/data.py::season_period` dà "stagione fino a oggi" (o l'ultimo anno senza stagione) al sito.

## Decisions

- **Periodo**: stagione fino a oggi, come la vista "Tutta la stagione" del sito, così bot e sito danno gli stessi numeri. "Da sempre" senza limite renderebbe le percentuali poco utili (comprendono stagioni passate) e senza stagione non ha un inizio. `season_period` e `MAX_PERIOD_DAYS` passano in `schedule/service.py` accanto a `counting_period`; il sito li importa da lì (il bot non deve importare `dashboard`, che dipende da pandas). Stagione futura: `season_period` dà inizio > fine e il comando risponde "fuori stagione" come `/stats`.
- **Numeri**: `service.player_stats` chiama `compute` sul periodo e prende la riga del giocatore. Nessuna query nuova: la squadra è piccola e così il denominatore è identico a `/classifica` e `/stats`.
- **Chat**: privato e gruppo, come `/classifica`. Le presenze della squadra sono già pubbliche nel gruppo tramite `/classifica`.
- **Identità**: giocatore da `roster.by_telegram_id`; serve `registered` (come `/sito`). Staff escluso con messaggio dedicato, coerente con "Staff escluso dalle statistiche".

## Risks / Trade-offs

- `compute` calcola tutti i giocatori per mostrarne uno: costo trascurabile con una squadra.
