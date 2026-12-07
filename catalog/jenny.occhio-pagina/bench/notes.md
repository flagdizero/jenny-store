# Occhio sulla pagina — bench notes

Tried without the phone (no jenny_s22 here): manifest `check` green,
`ruff` clean, and the whole `run.py` exercised with a fake `ctx`
(29 assertions, all passing).

1. **Regole**: "scende sotto i 300 euro" → `below 300.0`; "quando cambia" →
   `changed`; `contains`/`disappeared` senza `rule_target` rifiutano e
   chiedono il testo a Jenny; duplicati (stesso URL) rifiutati.
2. **Check**: `below` scatta a 299 e tace a 349; senza prezzo in `observed`
   rifiuta e chiede a Jenny di guardare di nuovo; `changed` fa da base alla
   prima lettura e scatta alla seconda diversa; `disappeared` scatta quando
   il testo non c'è più.
3. **Orari**: `set_schedule` con `["07:30", "21:00"]`; `wake` senza controlli
   non apre turni (`wants: []`); con controlli apre `say: check_due` e sposta
   i momenti dopo quello suonato.
4. **Stato/schedine**: `tell` corto ("1 watched, 1 hit."); componenti su
   `state` + `watches where status=hit`.

Not tried: the Italian screen (the emulator is in English).

## Tried on jenny_s22 (English interface), 2026-12-07

Copied `payload/` to `files/workspace/apps/occhio-pagina/`: the app loads
not broken. Created notebook "Occhio", placed the app on its board.

1. **watch_add via gateway**: "avvisami quando scende sotto i 300 euro" →
   `rule below 300.0`; `wants.json` holds the two check moments; cron
   registered both jobs ("Check the watched pages").
2. **record_check hit**: observed "Prezzo: 279 euro" → hit, answer uses the
   `hit` says template; board slips show watched 1 / hits 1 / last run, the
   Hits slip lists the row; screen Home + Hits pages render with the badge.
3. **Live wake turn**: set schedule to 21:38 local, cron fired at 21:38:00,
   the wake turn opened, Jenny called `watches.query`, visited the page with
   her own tools, then `record_check` with `status: error` (the test link has
   no price). Chat message, in the user's language: the page shows no price,
   send the real shop link and she will watch it. Board and screen updated
   live (`error` badge, "1 WATCHES, NO HITS").
4. Cleaned up: test watch deleted, schedule back to 09:00/19:00, test wiki
   and app data removed from the emulator.
