# German words

A deck of twenty German words, reviewed one card at a time in this notebook.
`words` gives each word in German (`de`) and its meaning in the notebook's language; it is
shared and read-only. `answers` keeps every answer in this notebook; the last one per word
counts. The app's state says how many words the user knows.
When the user asks to practise in chat, show one word, wait for the meaning, then record the
answer with `answers.add` (known true or false). Do not record an answer the user did not give.
