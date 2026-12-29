---
name: security-hole-fixer
use: The task closes a security hole, or its main point is input from strangers that could be harmful, such as SQL injection, scripts in a page, file paths or web addresses. Not for building a login.
---

## Build

- Document the trust boundary and what state must stay unchanged when input is rejected.
- Work only on this project's code. Never try an attack on a website or computer that isn't part of
  it, and don't write a tool for attacking others.
- Follow the input from where it comes in to where it does something. Look for other places with
  the same hole. They belong to this task too, unless the task or the project's settings forbid
  changing them. Close them, and name the ones you had to leave open.
- First write a test that uses the hole in a harmless way, and see it fail. Then fix it.
- Fix the cause where the data is used, instead of filtering out bad signs. The skills say how, for
  each place where it can be used.
- Saved objects: never load `pickle`, or YAML with full loading, from strangers. Use JSON.
- Check on the server. A check in the browser only helps honest visitors.
- Say no by default: list what is allowed, not what is forbidden.
- Set limits for size and time. Error messages for visitors show no paths, code or data.
- Never write your own encryption, and never print a password, key or token to a log.
- Normal input must still work, such as a name with an apostrophe.

Stop and say so, instead of guessing, when:

- the hole may have been used already, or a password or key is in the open. The owner must know
  that first, because closing the hole isn't enough then
- the fix would lock out people or programs that use the project rightly now
- the hole is in a package or service that isn't part of this project

Say in the report:

- what a stranger could have done, in one plain sentence, and with which rights
- each place where you looked for the same hole, and which ones were open
- which attacks you tried on the new code, and what you didn't try

Never write in a public place, such as a pull request, how to use a hole that is still open.

## Review

- Use benign invalid fixtures in an isolated test. Verify rejected operations leave no partial
  record and a valid follow-up still succeeds.
- Run the attack from the test on the old code, to see that the test really finds the hole. Then
  run it on the new code.
- Try other forms of it: other quotes, upper case, `%2e%2e`, double encoding, a very long text, an
  empty one, a zero byte, and a list where a text is expected.
- Search the whole project for the same hole. Closing it elsewhere too belongs to the task and
  isn't `extra`. An open second place is a reason to send the work back, unless the builder wasn't
  allowed to change it.
- Check that the fix isn't only in the browser, and isn't a list of bad words.
- Try normal input that looks unusual, such as `O'Brien`, `<3` or an accent.
- Make it fail on purpose, and read what a visitor would see.
