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

Not tried: the real turn on jenny_s22 (wake → browse → record_check),
the Italian screen, the board slips.
