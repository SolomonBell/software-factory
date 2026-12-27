---
use: Secrets or settings stand in the code, and should come from outside.
---

1. List every place that uses one: the program, tests, scripts, the checks on GitHub, the host's
   settings, a container file.
2. Choose clear names, such as `MAIL_API_KEY`. Look if the project has names like that already.
3. Read them all in one place when the program starts. If one is missing or empty, stop with its
   name and where to set it. Never use a built-in value in its place.
4. Tests get made-up values that are clearly made up, such as `test-key-not-real`, and never need
   the real ones.
5. Add an example file with all names, one line each on what it is for and where to get it, and no
   value.
6. Put the real file into `.gitignore`, and check with `git check-ignore`. If Git knows the file
   already, ignoring doesn't help: take it out with `git rm --cached` too.
7. In a web page, nothing is secret. What is built into its files can be read by everyone, also
   from an environment variable. A call that needs a key has to go through a server.
8. Look at what gets printed: errors, the list of settings, `--verbose`, the checks on GitHub.
9. Give the owner the list of names to set at each place, before the change is used. Otherwise the
   app stops there.
