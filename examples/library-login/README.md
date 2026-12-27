# Example: a sign-in for the small library

This is [the web page of a small library](../library-page/README.md) again, with one addition. Anybody
can look at the books. Only the staff can mark a book as returned, after signing in with a name and
a password. **The library, its books and all loans are made up.**

It was built with the help of the login builder and the secret keeper, two of the factory's
[specialists](../../docs/specialists.md#the-list). It is an example to learn from, and
[not ready for a real website](#what-a-real-website-needs).

## Do it yourself

You need Python 3.11 or newer, and nothing else. There is no ready-made account, so you make your
own first. Open a terminal and go to the main folder of this repo.

1. Make the key. That is a long random text that protects the passwords:

   ```sh
   python examples/library-login/staff.py key
   ```

2. Add a person, such as Nora. The program asks for a password twice. **You don't see anything while
   you type,** and that is right. It needs 15 to 128 characters. Several words in a row are easy to
   remember, and spaces are allowed. Take one that you use nowhere else:

   ```sh
   python examples/library-login/staff.py add Nora
   ```

3. Start the server. That is the program that answers the browser:

   ```sh
   python examples/library-login/server.py
   ```

4. Open <http://127.0.0.1:5214> in your browser. Below the books is the part "For the staff".
5. Sign in. Capitals don't matter in the name, but they do in the password.
6. Press "Return" next to a book. It leaves the list, and the late books too if it was late.
7. Press "Sign out".
8. To end the server, press Ctrl+C in its window.

**If the port is used,** choose another one, and open the address that the server then prints:

```sh
python examples/library-login/server.py --port 5400
```

**If you forget the password,** nobody can look it up, because it isn't saved anywhere. Delete the
file `examples/library-login/data/staff.json`, and add everybody again.

Good to know:

- The server reads the accounts only when it starts. After adding somebody, start it again.
- A restart signs everybody out and brings all loans back, because the server makes a new copy of the
  made-up database each time.
- Every return gets the day 2025-06-30, the last one that the made-up library knows. If you look at
  the late books of an earlier day, the book is still there, because it was late then.
- There is no undo for a return.

## How a sign-in works

**The password is never saved.** The file `data/staff.json` has only a hash of it. That is a number
calculated from the password, and there is no way to calculate back. To check a password, the server
does the same calculation again and compares.

- It is slow on purpose, and took about 0.4 seconds on the computer where it was built. You hardly
  notice that, but somebody who stole the file and wants to try millions of passwords does. The method
  is called scrypt.
- Each person has an own random addition, the salt. So two people with the same password have
  different hashes.
- The key from step 1 is mixed in too. Whoever steals only `staff.json` can't even begin to try. This
  doesn't help if somebody takes the whole `data` folder, because the key is in it.

**The browser gets a number.** After signing in, it would be tiring to send the password each time.
So the server makes up a long random number and gives it to the browser in a cookie, a small note that
the browser sends along with each request. The server remembers whom the number belongs to.

- The number ends 30 minutes after the sign-in, or at once when you sign out. The server forgets it,
  so a copied cookie is worth nothing any more. Each sign-in gets a new number.
- Scripts can't read the cookie (`HttpOnly`), and the browser doesn't send it when another website asks
  (`SameSite=Strict`). The server also checks from which page a request comes (`Origin`), and refuses
  all others.

**Guessing is slow.** A wrong name and a wrong password get the same answer after the same work, so
nobody can find out who works here. After 5 wrong tries within 5 minutes, the server doesn't check any
more passwords until the oldest of these tries is 5 minutes old. This counts for everybody together,
because all requests come from the same computer. So somebody at this computer could make the staff
wait, but never for good.

**The server decides, not the page.** The page hides the buttons from people who aren't signed in.
But a request can be written without the page, so the server checks the sign-in each time.

## Where the secrets are

| Secret | Where | If it is lost |
| --- | --- | --- |
| The key | `data/key`, or the variable `LIBRARY_LOGIN_KEY` | All passwords are wrong. Delete `staff.json` and add everybody again |
| The hashes | `data/staff.json` | Add everybody again |
| Who is signed in | Only in the memory of the server | Everybody signs in again |

`data` stands in the [`.gitignore`](.gitignore) of this folder, so Git never saves it. On Linux and
Mac, only your own user can read the files. If the variable is set, the file isn't read. It needs at
least 32 characters, and must be set for `staff.py` and for the server alike. Without a key or without
staff, the server says what is missing and doesn't start.

## The addresses

An API is a way for programs to ask another program something. [The old page explains
it](../library-page/README.md#what-an-api-is). All its addresses work here too, and these are new:

| Address | Who | What it does |
| --- | --- | --- |
| `GET /api/me` | Everybody | Says who is signed in, or `null` |
| `GET /api/loans` | Staff | Lists the books that are on loan, but not who has them |
| `POST /api/sign-in` | Everybody | Takes `name` and `password`, and gives the cookie |
| `POST /api/sign-out` | Everybody | Ends the sign-in on the server and clears the cookie |
| `POST /api/return` | Staff | Takes the number of a `loan`, and marks it as returned |

`GET` only reads, and `POST` changes something. The content of a `POST` is JSON, such as
`{"loan": 7}`. The new errors, in the order in which the server checks:

| Status | When | Sentence |
| --- | --- | --- |
| 405 | Something else than `POST` is used for a change | `Only POST works here.` |
| 403 | The request comes from another website, or doesn't say from where | `Only the library's own page can do this.` |
| 415 | The content isn't marked as JSON | `The content must have the type application/json.` |
| 411 | The length is missing | `The request must say how long its content is, with Content-Length.` |
| 413 | The content is too long | `The content can have at most 4096 bytes.` |
| 401 | Nobody is signed in, or not any more | `Only the staff can do this. Please sign in.` |
| 400 | Something follows after a question mark | `This address takes nothing after a question mark.` |
| 400 | The content is broken | `The content must be complete JSON in UTF-8.` |
| 400 | A field is missing, unknown or of the wrong kind | `Send name and password, both as text, and nothing else.` |
| 400 | The same, for signing out | `Send {} and nothing else.` |
| 400 | The same, for a return | `Send loan, a whole number from 1 to 999999999, and nothing else.` |
| 429 | There were too many wrong tries. `Retry-After` has the seconds to wait | `Too many wrong tries. Try again in 5 minutes.` |
| 401 | The name or the password is wrong | `The name or the password is wrong.` |
| 404 | The loan doesn't exist | `There is no loan with this number.` |
| 409 | Somebody returned the book before | `This book was returned already.` |

## What a real website needs

The server listens only on `127.0.0.1`, which every computer uses for itself. No other computer can
reach it. That is the reason why some things may be missing here. **A real website needs at least:**

- **An encrypted connection (HTTPS).** Here, the password travels as plain text, but only inside your
  computer. On the internet, others on the way could read it. The cookie then also needs the mark
  `Secure`, so that it never travels without encryption. It is missing here because there is no
  HTTPS, and some browsers are known to drop such a cookie then. That wasn't tried.
- **A way back for a forgotten password,** such as a link by email that works once and for a short
  time. This is hard to build safely, because whoever can use it gets in without the password.
- **A second step,** such as a code from the phone, so that a stolen password alone isn't enough.
- **Limits for each account and each sender,** and not one for all together. Otherwise a stranger
  could keep the staff waiting all the time.
- **A way to remove people and to change a password,** which also ends their sign-ins.
- **A large list of common and leaked passwords** to refuse. Here it is a very short one.
- **A record** of who changed what, backups, and a real web server in front.

It is often better to use a ready-made service or a widely used library for this than to build it.

One more thing to know: a browser keeps cookies for each computer, and not for each port. If you open
another program at `127.0.0.1` in the same browser while you are signed in, it gets this cookie too.
Only run programs there that you trust.

## What was tried

The server and `staff.py` were tried on Linux with Python 3.11, 3.12, 3.13 and 3.14. The page was tried
in Chromium 159 at widths of 320 and 1280 pixels, in light and dark, with the keyboard alone, and with
a server that had ended. Windows, Mac, other browsers, a real phone, a password manager and a screen
reader (a program that reads the page aloud) weren't tried.
