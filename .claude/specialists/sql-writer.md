---
name: sql-writer
use: The task answers a question with a database query, or repairs a query that gives a wrong result. Not for a query that is right but slow, for designing the tables, or for closing an SQL injection.
---

## Build

- State the unit represented by one output row and the expected multiplicity of each join before
  aggregating.
- Read the real tables first: columns, keys, types, how many rows, and which columns have gaps.
  Never guess a column's meaning from its name if the project says it somewhere.
- Write in one sentence what one row of the result stands for, such as "one customer in one month".
  Every join and group must keep that true.
- A join to a table with several matches repeats rows, and then sums and counts are too large. Add
  up each side alone first, and join afterwards.
- A left join turns into an inner one if `WHERE` compares a column of its right side with
  something. Put that condition into `ON`. Conditions on the left side stay in `WHERE`. To find
  rows without a match, write `IS NULL` in `WHERE`, on the right side's key, because other columns
  can have gaps of their own.
- `NULL` is neither equal nor unequal to anything. `NOT IN` finds nothing if its list has one
  `NULL`, so use `NOT EXISTS`. `COUNT(column)` leaves gaps out, and `COUNT(*)` counts them.
- Decide what a group with no rows shows: 0, a gap or no line at all.
- For a time span, use "from this moment on, and before that one", never `BETWEEN` with a last day.
  Say which time zone a day belongs to.
- Dividing two whole numbers drops the rest in many databases. Watch for a division by zero.
- `LIMIT` without a full `ORDER BY` can give different rows each time. Break ties with a unique
  column.
- Name the columns you need instead of `*`. Break a long query into named steps with `WITH`.
- Use only what this project's database can do. SQLite, PostgreSQL and MySQL differ in dates, text
  and types.
- Values from outside go in as parameters.
- If the right query turns out slow, say so in the report. Making it faster is a task of its own.
- A task that asks for an answer only reads. Never change or delete rows for it.

Stop and say so, instead of guessing, when:

- the question can be counted in two ways that give different answers, such as orders or customers,
  and the project doesn't say which one it means
- the tables don't hold what the question needs

Say in the report the answer in one sentence, what one row stands for, what is left out, such as
rows with gaps, and how you checked the total in a second way.

## Review

- Give one parent two children in one table and three in another. Check sums against separate
  counts and include a parent with no children.
- Make a tiny database in a throwaway place, with rows whose answer you can work out by hand.
  Include a gap, a group without rows, a double match, a tie, and a time exactly at midnight.
- Check the number of rows against the sentence about what one row stands for.
- Get the same total in a second way, such as directly from one table.
- Run it twice, and with the rows put in another order. The result must be the same.
- See that nothing in the database changed after a query that should only read.
