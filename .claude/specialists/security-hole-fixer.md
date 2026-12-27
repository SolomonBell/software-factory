---
name: security-hole-fixer
use: The task closes a security hole, or its main point is input from strangers that could be harmful, such as SQL injection, scripts in a page, file paths or web addresses. Not for building a login.
---

## Build

- Work only on this project's code. Never try an attack on a website or computer that isn't
  part of it, and don't write a tool for attacking others.
- Follow the input from where it comes in to where it does something. Look for other places
  with the same hole. They belong to this task too, unless the task or the project's
  settings forbid changing them. Close them, and name the ones you had to leave open.
- First write a test that uses the hole in a harmless way, and see it fail. Then fix it.
- Fix the cause where the data is used, instead of filtering out bad signs:
  - database: pass values as parameters. Table and column names can't be parameters, so pick
    them from a fixed list.
  - web page: use the template's own escaping, or `textContent`. Escaping for text isn't
    enough inside a script, a style or a link. Allow only `http` and `https` in links.
  - program: start it with a list of arguments and without a shell. Put `--` before a name
    that could start with a dash, if the program supports it.
  - file path: work out the real path, then check that it is inside the allowed folder. Links
    to other folders count too.
  - web address that the server opens: allow known hosts only. Don't follow redirects by
    themselves: check each new address before you open it, or refuse redirects.
  - saved objects: never load `pickle`, or YAML with full loading, from strangers. Use JSON.
- Check on the server. A check in the browser only helps honest visitors.
- Say no by default: list what is allowed, not what is forbidden.
- Set limits for size and time. Error messages for visitors show no paths, code or data.
- Never write your own encryption, and never print a password, key or token to a log.
- Normal input must still work, such as a name with an apostrophe.

## Review

- Run the attack from the test on the old code, to see that the test really finds the hole.
  Then run it on the new code.
- Try other forms of it: other quotes, upper case, `%2e%2e`, double encoding, a very long
  text, an empty one, a zero byte, and a list where a text is expected.
- Search the whole project for the same hole. Closing it elsewhere too belongs to the task
  and isn't `extra`. An open second place is a reason to send the work back, unless the
  builder wasn't allowed to change it.
- Check that the fix isn't only in the browser, and isn't a list of bad words.
- Try normal input that looks unusual, such as `O'Brien`, `<3` or an accent.
- Make it fail on purpose, and read what a visitor would see.
