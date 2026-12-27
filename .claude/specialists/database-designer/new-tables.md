---
use: The task needs new tables.
---

1. Write each thing that the app talks about as a word, such as customer, order, product. Those are
   the first tables. Write one sentence for each on what one row is.
2. Between two of them, ask in both directions: can one have many of the other? If yes both times,
   a table in between holds both keys, and one pair can be there only once.
3. For each column, ask: can it be empty, can it be there twice, what is the smallest and largest
   value? Write that into the table as a rule.
4. A state such as "open" or "paid" gets a list of allowed values. If it matters when it changed,
   save each change as a row.
5. Decide for each foreign key: delete the children too, refuse to delete the parent, or leave them
   without one. For things that were paid or signed, refuse.
6. Leave out what can be worked out from other columns, unless it must stay as it was at the time,
   such as the price of an old order.
7. Write the five most important questions of the app as queries, and run them on made-up rows. If
   one gets very hard, the tables don't fit yet.
8. Draw the tables as a small picture or list for the project's guide.
