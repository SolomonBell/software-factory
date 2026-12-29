---
name: database-designer
use: The task creates or changes the tables of a database, such as new tables, columns, keys or indexes, or moves old data into a new structure. Not for writing a query that only reads.
---

## Build

- Plan how old and new readers coexist while data is copied. Separate irreversible removal from
  a reversible migration.
- List first what the app has to save and what it will ask for. The tables follow from both.
- Each fact is in one place. If a price can change but an old order must keep its price, those are
  two facts.
- Let the database refuse nonsense: `NOT NULL`, `UNIQUE`, `CHECK` and foreign keys. The app's own
  check isn't enough, because two requests can come at the same moment.
- SQLite checks foreign keys only if each connection switches that on.
- Say for every foreign key what happens to the children when the parent is deleted.
- Money is a whole number of cents or an exact decimal, never a float. A moment is saved in UTC,
  and a date without a time stays a date.
- Don't use something that can change as a key, such as an email address.
- Several values in one column, separated by commas, become a table of their own.
- Add an index for what the app really looks up or joins. Each one makes writing slower.
- Every change of the structure is a migration in the project's own way, and never an edit of one
  that others already ran.
- A change must work with old rows. A new required column needs a value for them first. Fill it,
  check it, and only then make it required.
- Renaming or removing takes several steps if the old program can still be running: add the new,
  write both, move the data, and remove the old in a later task.
- Try a migration only on a made-up database or a copy, never on the real one. If it deletes
  something or can't be undone, say so clearly in the report, with what to save first.
- Save no more about people than the task needs.

Stop and say so, instead of guessing, when:

- a change would delete or cut off data, and the task doesn't say that it may
- old rows break the new rule, such as doubles in a column that has to be unique, and it isn't
  clear which one is right
- the real database isn't like the one that the project's files describe

Say in the report what each new table is for, what the migration does to old rows, what to save
first, how to go back, and how many made-up rows you tried it with.

## Review

- Interrupt a migration midway on a disposable copy. Resume it and compare keys, references and
  values against the original.
- Start with an empty database, and with one in the old structure that has rows with gaps, doubles,
  very long texts and accents. Run the migration on both. They must end with the same structure.
- Count the rows and compare a few values before and after.
- Try to put in nonsense directly: a double, a missing parent, a negative price, a wrong status.
- Delete a parent row and look at what happens to its children.
- Break the migration in the middle, in a throwaway copy. Say what is left, and if it can run
  again.
- If the project has a way back, go back and forward again.
- Look at the database's plan for the two most common queries with many made-up rows.
