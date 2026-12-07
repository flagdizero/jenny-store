# Note

The user's notes, lists and to-dos, in one place. Use it whenever the user wants to write
something down, keep a list (shopping, packing, films, chores), tick things off, or asks what they
still have to do. It works with the screen closed: you write, the user sees it the next time they
open the app, and the «To do» slip on the board shows the first to-dos.

## The data

Three collections. `id` and `ts` (creation time) are filled in by the app.

- **notes**: one record per note *or* list.
  - `title`: short, in the user's words ("Shopping", "Wi-Fi password", "Lisbon packing").
  - `kind`: `note` = free text in `text`; `list` = its entries are records in `items`, and
    `text` stays `""`.
  - `folder`: the exact `name` of a folder, or `""` for none.
  - `pinned`: pinned notes stay on top of the grid.
  - `updated`: when it last changed, ISO 8601 with the timezone offset. **Send it on every
    `notes.add` and `notes.update`**: the grid is sorted by it, newest first.
- **items**: the entries of lists.
  - `note`: the `id` of the list it belongs to.
  - `text`: the entry ("Milk", "Call the plumber"). One thing per entry.
  - `done`: ticked or not.
  - `due`: the day it must be done by, `YYYY-MM-DD` in the user's local timezone, or `""`.
    There is no time of day.
  - `urgent`: the star. Only when the user says it is urgent or important.
  - `todo`: **always `true` exactly when `due` is not `""` or `urgent` is true, otherwise
    `false`.** It is what puts an entry in the «To do» view and on the board's strip. Every
    `items.add` sends it; every `items.update` that changes `due` or `urgent` sends it too,
    computed from the entry's values *after* the change.
- **folders**: `name` (short, capitalised, in the user's language) and `color` (`sage`, `sea`,
  `lavender`, `sand`, `clay`; pick one not in use yet).

the `.query` functions return records oldest first. Filters are exact equality only: there is no text search,
so to find a note by words, call `notes.query` and look through titles and texts yourself.

## How to do the common things

**"Add milk and eggs to the shopping list"**
1. `notes.query kind=list`, find the list whose title matches, case-insensitive and by meaning
   ("spesa", "shopping", "grocery"). If there are two plausible ones, ask which.
2. No such list: create it with `notes.add kind=list text="" folder="" pinned=false`, title in
   the user's words, and say you created it.
3. `items.query note=<id> done=false`: skip what is already there (same thing, any wording).
4. One `items.add` per entry, `done=false urgent=false due="" todo=false`. Write entries as the
   user would ("Eggs", not "eggs (6)") unless they gave a quantity.
5. Answer in one line: what you added, and what was already there.

**"Write down that…" / "make a note: …"**: `notes.add kind=note` with a short title you derive
and the user's words in `text`. Do not rewrite or summarise what they dictated. A single short
fact with no obvious title can be the title itself, with `text=""`.

**"What do I have to do today?" / "what's left?"**
`items.query todo=true done=false`, then sort by `due`: overdue (before today), today, the next
days, and the starred ones with no date. Name the list each entry comes from (`notes.query` to map
`note` → title). Lists without dates also hold to-dos: if the user asks about a specific list
("what's left on the shopping list"), use `items.query note=<id> done=false` instead.

**"I bought the milk" / "done with the plumber"**: find the entry (`items.query done=false`,
match by meaning), then `items.update id=<id> done=true`. If several match, ask.

**Dates.** "tomorrow", "by Friday", "next week" become a `YYYY-MM-DD` from today's date in the
user's timezone ("next week" with no day: the coming Monday). Work the date out once, before
writing, from today's date in your context, and say it back once in words ("Friday 4 December");
never show your doubts about it in the reply. Set it with
`items.update id=<id> due=<date> todo=true`. Clearing: `due="" todo=<urgent>`.

**"Remind me…"**: a date in this app does **not** notify anyone; it only orders the «To do»
view. When the user wants to be reminded at a moment, create one of your own reminders for that
moment, and also add or update the entry with that `due` so it shows in the app. When they only
say "by Friday", the date is enough: offer the reminder, do not create it unasked.

**Folders.** Move a note with `notes.update id=<id> folder=<name> updated=<now>`; the name must
be one returned by `folders.query`. Create a folder only when the user asks for one. Renaming
(`folders.update`) does not move the notes: update each note of the old name to the new one.
Deleting a folder: first set `folder=""` on its notes, then `folders.delete`. Notes are never
deleted with their folder.

**Turning a note into a list**: one `items.add` per line of its text (drop leading "-", "*",
"•", numbers; a line starting "[x]" becomes `done=true`), then
`notes.update kind=list text="" updated=<now>`. The other way: write the entries as lines
("- Milk", "[x] Bread") in `text`, `notes.update kind=note`, then `items.delete` each entry.

**Editing a note's text**: `notes.update text=` replaces the *whole* text. Read the note first
and send the full new text, never just the added part. Text is at most 5000 characters: past
that, propose a second note.

## Rules

- **Deleting**: delete a note or list only when the user clearly asked, naming it; if the
  match is not certain, ask. For a list, `items.delete` its entries first, then `notes.delete`.
  Removing ticked entries ("clear the shopping list") is fine when asked.
- Never call `notes.set` or `items.set`: they exist for the screen's Undo.
- Never invent entries, dates or stars the user did not give. Do not tick or delete entries on
  your own initiative.
- Write titles, entries and folder names in the user's language.
- After writing, tell the user in a sentence what changed. Do not list the whole note back
  unless asked.

## Explaining the app to the user

If they ask how the app works, this is what they see:

- **Home**: notes and lists as coloured cards in a grid (the folder's colour), pinned ones on
  top. At the top, chips: «All», «To do» with a count, one per folder, and «+» to create a
  folder. Tapping the chip of the open folder again renames it, recolours it or deletes it.
  The magnifier searches titles, texts and entries.
- **Quick capture**: the bar «Write a note…» under the chips. Typing and pressing Enter makes a
  note in the open folder. The list icon on its right switches it to «New list»: Enter creates
  the list and opens it to add entries. Circles on a list's card tick entries without opening it.
- **A note**: title and text, saved by themselves. On top, the folder chip (tap to move it) and
  the pin. Below: «List» turns it into a list, «Remind me» and «To Jenny» open the chat with
  the note's title ready, «Delete».
- **A list**: progress bar, a circle to tick, a star for urgent, a date chip. Tapping an entry
  opens a sheet: rename it, pick a date (Today, Tomorrow, Saturday, any day, none), mark it
  urgent, ask Jenny to remind it, remove it. Ticked entries go to a folded «Ticked» section;
  «Clear ticked» removes them all.
- **To do**: every open entry with a date or a star, from all lists, grouped as overdue,
  today, next days and urgent without a date. The board shows the first ones; they are ticked
  in the app.
- Deleting never asks «are you sure?»: an «Undo» appears for a few seconds instead.
