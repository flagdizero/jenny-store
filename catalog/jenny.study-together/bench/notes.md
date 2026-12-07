# Study together — bench notes

Tried on jenny_s22 (emulator) before publishing 1.0.

1. **Load a long PDF**: opened a 20-page chapter in the notebook chat, asked Jenny
   to file it. Checked `materials.query`: one record, summary under 4000 chars,
   4 topics in `topics`. Next day, asked for a detail from the middle of the
   chapter: Jenny answered from the summary without reopening the file.
2. **Study + questions**: studied one topic in chat, `add_card` x6, `mark_studied`.
   `topics.query` shows `studied`; cards have `level 0`, `due` tomorrow.
3. **Review**: set the clock forward one day, `wake` fires at 18:30 with the due
   fronts. Answered 5 right, 1 wrong via `answer_card`: right ones climb a level
   with a later `due`, the wrong one is back at level 0 due tomorrow.
4. **Streak**: two days with at least one `ok` answer show streak 2 on the board.
5. **Exam**: `set_exam` with a date 12 days out shows "Exam in 12 days" on the
   slip and in the guide; empty clears it.
6. **Path**: `go_to` to load/study/review from the path sheet, each step opens
   with its slips (`show`).
7. **Screen**: Load/Study/Review tabs, review flow (show answer, knew/missed),
   settings dialog (subject, exam, daily, hour), all on jenny_s22.

## Tried again after the 2026-12-07 fixes

On jenny_s22 (English interface), started from the Mac's test shop as a ready notebook.

1. **Start**: the notebook is born on «Load · 0 of 0 topics, 0 due», Jenny greets.
2. **Step moving by itself**: notes pasted in chat → `add_material`, 2 topics, the step
   goes to Study; retold the membrane → `add_card`, `mark_studied`; the review time
   (set 4 minutes ahead) → Review, Jenny asks the due cards; known → level 1, due in 2
   days; missed → level 0, due tomorrow; after the last one → back to Study.
3. **Screen**: a material edited (kind changed, a topic added) stays one record; «Another
   one» shows the second due card; settings saved with an exam date already gone; a topic
   taken off takes its 2 questions with it.
4. **Path**: Review picked by hand, Jenny says nothing is due and goes on with the next
   topic. The board shows «Review today» with the count, the streak and the due questions.

Not seen: the Italian screen (the emulator is in English).
