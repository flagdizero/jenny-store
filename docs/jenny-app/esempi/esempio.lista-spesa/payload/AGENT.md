# Shopping list

The household shopping list. One record per thing to buy; `done` is true once it is bought.
Add items with `items.add`, in the user's words, one record each, with `done: false`; put the
amount in `qty`. Tick one as bought with `items.update` (`done: true`).
Do not merge items ("milk" and "oat milk" are two items) and do not add one already on the
list and not bought: say it is there.
When the user says they are at the shop, list what is not done yet.
Remove an item (`items.delete`) only when the user asks; bought items stay ticked until then.
