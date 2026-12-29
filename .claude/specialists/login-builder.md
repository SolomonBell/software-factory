---
name: login-builder
use: The task builds or changes how people sign up, sign in, stay signed in, reset a password, or what each person may see. Not for keys and passwords that the program itself uses.
---

## Build

- Define which sessions must end on account changes and how already open tabs learn that access
  ended.
- Use what the project's framework offers, or a widely used free library. Never invent how
  passwords, tokens or signatures work.
- Save passwords only with a slow method made for them, such as Argon2id, scrypt or bcrypt, with
  the library's current settings. bcrypt takes only 72 bytes. Some versions silently ignore the
  rest, and others stop with an error. Prefer Argon2id. If the project has to keep bcrypt, refuse
  passwords over 72 bytes with a clear message. A letter such as é takes two bytes, so that can be
  fewer than 64 letters.
- Ask for at least 15 characters if the password is all that is needed, or 8 with a second factor.
  Allow at least 64, spaces and pasting. Have no rule about special characters. Refuse very common
  passwords with a list saved in the project.
- Wrong password and unknown address give the same answer and take about as long. That also counts
  for "forgot my password" and for signing up.
- Limit the tries for each account and each sender, and make the wait longer. Never lock an account
  for good, because strangers could do that to someone.
- A session is a long random text from the secure generator. Its cookie is `HttpOnly`, `Secure` and
  `SameSite=Lax` or stricter. Don't keep it in `localStorage`.
- Make a new session after signing in. Signing out, a new password and a deleted account end the
  old ones on the server too, and not only in the browser.
- With cookies, protect everything that changes something against forged requests from other
  websites.
- A link to reset a password works once and for a short time. Save only its hash. Build its address
  from the settings, and not from the request's `Host`.
- After signing in, only lead to pages of this website.
- Check on the server, for each request, if this person may do this with this one thing. A hidden
  button protects nothing. If a rule is missing, the answer is no.
- Never log passwords, tokens or reset links. Test with made-up people only.
- Say in the report what is missing, such as a second factor, and what the owner has to set up.

Stop and say so, instead of guessing, when:

- the task wants something less safe than these rules, such as sending a password by email
- the task depends on who may see or do something, and neither the task, the project nor its
  behavior today says it
- people have accounts already, and there is no way to change this that keeps them able to sign in

Say in the report too which of the attacks under "Review" you tried yourself.

## Review

- Use two disposable sessions. After revocation, verify the next protected operation follows
  policy and leaves stored data unchanged.
- Make two made-up people. Sign in as one and try to read, change and delete the other's things, by
  changing numbers in addresses and in what is sent.
- Compare the answers for a wrong password and an unknown address: text, status and time.
- Copy the cookie, sign out, and use it again. Do the same after a new password.
- Use a reset link twice, after its time is over, and for another person.
- Try 30 wrong passwords, and then the right one.
- Try a password with 200 letters, with spaces, and with an emoji.
- Send a changing request from another website's address.
- Put an outside address where the page goes after signing in.
- Look in the database, the logs and the error pages for passwords and tokens.
