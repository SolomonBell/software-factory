# Example: the small library on a web page

A page in your browser shows a small library. You can search for a book, and see which books are
late on a day. **The library, its books and all loans are made up.** They come from
[another example](../library/README.md), which makes the database.

It was built with the help of the API builder and the page builder, two of the factory's
[specialists](../../docs/specialists.md#the-list).

## Do it yourself

You need Python 3.11 or newer, and nothing else.

1. Open a terminal, go to the main folder of this repo, and start the server. That is the program
   that answers the browser:

   ```sh
   python examples/library-page/server.py
   ```

2. Open <http://127.0.0.1:5213> in your browser.
3. To end the server, press Ctrl+C in its window.

**If the port is used,** the server says so. A port is a number under which a program can be
reached. Choose another one, and open the address that the server then prints:

```sh
python examples/library-page/server.py --port 5300
```

At each start, the server makes a new copy of the database in a temporary folder. Ctrl+C deletes
it. If you close the window instead, a small folder can stay with your computer's temporary files.

## What an API is

An API is a way for programs to ask another program something. Here, it is two web addresses. They
answer with plain data instead of a page for people. The page uses them itself, and your own program
could do the same. The data has the form JSON, which almost every programming language can read.

You can open these addresses in your browser too, while the server runs. They only read, so asking
twice changes nothing and gives the same answer.

### The books

`/api/books` gives all books, sorted by their number (`id`), and at most 5 in one answer. Two fields
can follow after a question mark, with `&` between them:

- `search` has at most 100 characters. Each word must be somewhere in the title or in an author's
  name. Capitals and accents don't matter, so `oysterbell` finds Øysterbell.
- `after` gives only the books after this number. It is a whole number from 0 to 999999999.

The answer to `/api/books?after=10`:

```json
{
  "found": 12,
  "books": [
    {"id": 11, "title": "The Pirate Who Was Allergic to Sand", "authors": [], "copies": 1},
    {"id": 12, "title": "Goodnight, Grumpy Volcano", "authors": ["Ada Plumwit"], "copies": 1}
  ],
  "next": null
}
```

`found` counts all books that fit the search, also those in other parts. If nobody knows the author,
`authors` is empty. `copies` is how many the library owns, not how many are free. For the next part,
ask again with the same `search`, and with the number from `next` as `after`. `null` means that
there are no more.

### The late books

`/api/late` needs a `day` from 2025-01-01 to 2025-06-30, because the made-up loans end there. It
means the end of that day. On the last allowed day, a book isn't late yet.

The answer to `/api/late?day=2025-04-15`:

```json
{
  "day": "2025-04-15",
  "late": [
    {"title": "The Accountant of Dragons", "copy": 9, "due": "2025-04-02", "days_late": 13},
    {"title": "The Cloud Who Hated Rain", "copy": 4, "due": "2025-04-10", "days_late": 5},
    {"title": "Seven Ways to Fold a River", "copy": 7, "due": "2025-04-13", "days_late": 2}
  ]
}
```

One entry is one copy, and `due` is its last allowed day. This list always comes whole, because the
library has only 18 copies.

### When something is wrong

Each error has a number, called the status, and a sentence. The answer to
`/api/late?day=2025-02-30` has the status 400:

```json
{"error": "day must be a real day, written like 2025-06-30."}
```

| Status | When | Sentence |
| --- | --- | --- |
| 400 | The search is too long | `search can have at most 100 characters.` |
| 400 | `after` is something else | `after must be a whole number from 0 to 999999999.` |
| 400 | The day is missing or doesn't exist | `day must be a real day, written like 2025-06-30.` |
| 400 | The day is outside the half year | `day must be from 2025-01-01 to 2025-06-30.` |
| 400 | A field is unknown or comes twice | `Only these fields are allowed, each once: search, after.` (or `day.`) |
| 400 | The fields have broken letters, or there are more than 10 | `The part after the question mark can't be read.` |
| 403 | The server was asked under another name | `This server only answers on 127.0.0.1 and localhost.` |
| 404 | The address doesn't exist | `There is nothing at this address.` |
| 405 | A program wants to do something else than read | `Only GET and HEAD work here.` |
| 400, 414, 431 and others | The request is broken or far too long | `The server can't read this request.` |
| 500 | The server has a mistake. Its window shows the details | `Something went wrong in the server. Its window says more.` |

## What is missing before it could go online

The server listens on the address `127.0.0.1`, which every computer uses for itself. So no other
computer can reach it, and there is no option to change that. A page for others would need at least:

- an encrypted connection (HTTPS), so that nobody on the way can read along or change something
- a real web server in front. Python's own says that it isn't made for this
- limits on how often somebody may ask
- accounts, as soon as it shows anything about real members
- backups, as soon as the data can't simply be made again
- somebody who looks after it

## What it doesn't do

- **Change anything.** Nobody can lend or return a book here.
- **Show who has a book,** or which copies are free.
- **Know other days** than the half year of the made-up loans.

The server was tried on Linux with Python 3.11, 3.12 and 3.13. The page was tried in Chromium 159 at
widths of 320 and 1280 pixels, in light and dark, with the keyboard alone, with slow answers and
with a server that had ended. Windows, Mac, other browsers, a real phone and a screen reader (a
program that reads the page aloud) weren't tried.
