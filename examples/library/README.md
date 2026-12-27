# Example: the database of a small library

A small library lends books. It wants to know three things:

1. Which books are late on a given day?
2. How often was each book lent?
3. Which member had the most books at the same time?

One program makes a database for it, improves its structure and answers the questions. A database
is a set of tables with rules. This one is a single file, made with SQLite, which comes with
Python. **The library, its books, its members and all loans are made up.**

It was built with the help of two of the factory's
[specialists](../../docs/specialists.md#the-list): the database designer and the SQL writer. SQL is
the language for asking a database something. Such a question is called a query.

## What came out

- **Late:** on June 30, 2025, six copies were late. The worst one was 16 days late.
- **Lent most often:** "Soup for Beginners and Ghosts", 20 times. "The Encyclopedia of Unused
  Doors" was never lent.
- **Most books at the same time:** a tie. Fergus Picklemoor and Lucius Wafflebottom each had 6.

This is the program's whole answer:

```text
Rows in each table   version 1  version 2
  books                     12         12
  copies                    18         18
  members                    8          8
  loans                    147        147
  authors                    -          9
  book_authors               -         14

The answers are the same in both versions.

Late at the end of 2025-06-30
  The Accountant of Dragons            copy  9, due 2025-06-14,  16 days late
  The Snail Express                    copy 12, due 2025-06-20,  10 days late
  The Accountant of Dragons            copy  8, due 2025-06-22,   8 days late
  Knitting on the Moon                 copy 16, due 2025-06-24,   6 days late
  A Short History of Lost Socks        copy  2, due 2025-06-26,   4 days late
  Seven Ways to Fold a River           copy  7, due 2025-06-27,   3 days late

How often each book was lent
  Soup for Beginners and Ghosts         20
  A Short History of Lost Socks         19
  Knitting on the Moon                  18
  The Cloud Who Hated Rain              18
  The Accountant of Dragons             16
  The Snail Express                     14
  Midnight at the Button Factory        11
  Goodnight, Grumpy Volcano             10
  The Pirate Who Was Allergic to Sand    9
  How to Argue with a Lighthouse         6
  Seven Ways to Fold a River             6
  The Encyclopedia of Unused Doors       0

Most books at the same time
  Fergus Picklemoor                      6, first on 2025-06-24
  Lucius Wafflebottom                    6, first on 2025-04-11
```

How the program counts:

- A day means the end of that day. On the last allowed day, a book isn't late yet.
- A copy that comes back on a day is no longer out on that day.
- In the first question, one line is one copy. The library can have two copies of the same book.
- In the third question, two copies of the same book count as two.

The tests check the queries on a tiny library, where a person can work out each answer by hand.
They also count the made-up loans above a second time, without SQL. The answers were the same.

## The tables

| Table | One row is |
| --- | --- |
| `books` | one title |
| `copies` | one book on the shelf |
| `members` | one person who may borrow, with only a name |
| `loans` | one copy, lent once, with the day it was lent, the last allowed day and the day it came back |
| `authors` | one author (only in version 2) |
| `book_authors` | one author of one book, and the place of the name on the cover (only in version 2) |

## What the database refuses

The rules are in the database itself, so they also hold for another program that uses the file.
There is one exception, which is [below](#what-it-doesnt-show).

| Nonsense | What the database says |
| --- | --- |
| A loan of a copy that doesn't exist | `FOREIGN KEY constraint failed` |
| The same copy lent twice at the same time | `this copy is lent to somebody at that time` |
| A return before the loan | `CHECK constraint failed: returned_after_lent` |

A foreign key is a column that points to a row in another table. It also refuses a loan to a
missing member, and the removal of a book that still has copies. A check is a rule for the values
in a row. Another check refuses days that don't exist, such as February 30.

## The change from version 1 to version 2

In version 1, all authors of a book were in one text, such as `René Marzipan; Zoë Quillfeather`.
That makes it hard to find all books of one author. In version 2, each author has a row.

**No row is lost.** Before the old text goes, the program puts the names together again. They must
be exactly the old text for every book. If it isn't clear how to split a text, the change stops and
names the book. It doesn't guess.

**Nothing is ever half done.** The change is one transaction, which means that all of its steps
count or none does. The tests stop it before every single step, and once kill the program near the
end. Each time, the database was the same as before, and the change worked when it was tried again.

## Do it yourself

You need Python 3.11 or newer, and nothing else. Use the main folder of this repo:

```sh
python examples/library/library.py
```

It took about 0.1 seconds on an ordinary computer (Linux, Python 3.13, one 2.1 GHz processor core).
It makes no connection to the internet, and gives the same answers each time. Windows and Mac
weren't tried.

The database is then in `examples/library/data/library.db`. The program makes this file anew each
time. You can also choose the day of the first question, and another place for the file:

```sh
python examples/library/library.py --day 2025-04-15 --to my-library.db
```

It refuses to write over a file that you name with `--to`.

## What it doesn't show

- **Nothing about real libraries.** The loans are random, so no book is really more popular.
- **Two authors with exactly the same name** would become one author.
- **One name saved in two ways** would stay two authors. A computer can save the letter `é` as one
  sign or as two, and both look the same.
- **The exception to the rules:** SQLite checks foreign keys only for a program that switches this
  on with `PRAGMA foreign_keys = ON`. Without it, a program can still add a loan of a missing copy.
- **There is no way back** from version 2 to version 1. Copy a real database before you change it
  like this.
- **Size:** it was never tried with many rows, or with many people using it at once.
