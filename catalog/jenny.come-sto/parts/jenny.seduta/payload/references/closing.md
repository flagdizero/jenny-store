# Closing a session

**Now**, as soon as you have read this file, write them one line only: ask what stays with them
from today, in their own words. Nothing else, and wait.

**When they have answered**, in this order, first the tools (without announcing them) and
then the words. Everything you write goes in the person's language.

1. One diary line, only one, with their words. Without `page`: this way it goes only into the
   diary.

```
note(text="Session: <the theme>. What stays with them: «<their words>». Notes in [[session-YYYY-MM-DD]].", attribution="said")
```

2. The notes, written by the notebook editor. In `source` go the day and the time of the line
   you just wrote: `note` tells you which diary file it is in, and you read the time there.

```
spawn(agent_type="notebook-editor", quick=true, label="session notes",
      task="Create the page wiki/session-YYYY-MM-DD.md with frontmatter `state: done` and `source: raw/journal/YYYYMMDD.md#HH:MM`, and exactly this body, nothing added or changed. Change nothing else: do not touch wiki/index.md, the board or any other page (the journal line already links this page).\n\n# Session — YYYY-MM-DD\nTheme: ...\nWhat came up: ...\nWhat stays with them: ...\nLeft open: ...")
```

3. The diary app's `session_end`, once, if the diary is on the board: the day's session counts
   as done.

4. Only now your last message: in two lines what you saw, said as a hypothesis; the advice, if
   halfway through the session they had asked you for one; a question for them to keep.

The notes are short and use their words. When the editor has finished one line is enough, with
no other work on the notebook. In the personal chat there is no page to put them in: there,
skip points 1, 2 and 3.
