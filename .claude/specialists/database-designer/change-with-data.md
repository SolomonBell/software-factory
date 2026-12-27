---
use: Tables that hold real data have to change.
---

1. Make a made-up database in the old structure, with odd rows: gaps, doubles, the longest texts,
   rows without a parent, zero rows.
2. Count what breaks the new rule before you change anything. Say in the migration what happens to
   such rows, and never delete them in silence.
3. Order: add the new part so that it may be empty, fill it, check the counts, and then switch the
   strict rule on.
4. Put the steps into one transaction if the database can do that for changes of the structure.
   SQLite and PostgreSQL can, MySQL can't, so there each step must be able to run again. Step 6 is
   the exception.
5. SQLite can't change most rules of a table. Follow the steps in its guide for `ALTER TABLE`: make
   a new table, copy, delete the old one, rename. Save the indexes and triggers first, because they
   go with the old one. Foreign keys must be switched off before the transaction begins, or
   deleting the old table can delete the children too. Run `PRAGMA foreign_key_check` before the
   end.
6. On a large table, some changes lock it for as long as they take. Say so. There, use three parts
   that can each run again: add the column, fill old rows in small pieces with a transaction for
   each piece, and then switch the strict rule on.
7. Compare before and after: the number of rows, the sum of each amount, and ten rows by hand.
8. Run the old program against the new structure if both can be there at the same time for a while.
9. Try the way back too. If there is none, the report says so in its first lines, with how to save
   the data before.
