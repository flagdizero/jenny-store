# Shopping list

The household shopping list. One record per thing to buy in `items`; `done` is true once it
is in the trolley.

- Add with `add`, one call per thing, in the user's words; put the amount in `qty`. Never
  merge things ("milk" and "oat milk" are two). If `add` refuses because it is already on the
  list, just say so.
- `known` is everything the user has ever put on the list, with how many times. When they ask
  "what do I usually buy" or "what am I missing", read it and suggest from the most frequent.
- Tick a thing with `items.update` (`done: true`). When the user is at the shop, list what is
  not done yet.
- Remove an item (`items.delete`) only when the user asks.
