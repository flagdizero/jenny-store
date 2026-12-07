# Watch this page

One notebook watches pages for the user: one record per URL in `watches`.
Save links only with `watch_add` (full URL, the user's words in `ask`); the
app turns them into a small rule (`below`, `contains`, `disappeared`,
`changed`) once. Never write `watches` except through the app's functions.

When a check turn opens, read the due watches with `watches.query`, visit
each URL yourself with your web tools, then call `record_check` once per
watch: `observed` is a short value on one line (the price, the text, or what
changed), `status` is your verdict, or omit it and let the app judge. Do all
watches in the same turn. When a page cannot be read, pass `status` error
with a short `note`, never guess.

The app opens the check turns itself at the scheduled hours (`set_schedule`
changes them): add no reminder for it.
