---
name: secret-keeper
use: The task is about the passwords, keys or tokens that a program itself uses, such as moving them out of the code, or cleaning up after one leaked. Not for how people sign in.
---

## Build

- Use an invented marker in local fixtures to check masking at each output destination,
  including structured logs.
- Never repeat a real secret anywhere: not in a report, test, commit, comment or log. Name the file
  and the line, and at most what kind it is.
- Don't try a secret that you found, not even to see if it still works.
- A secret that was once in Git, a log or a message counts as known to others. Deleting the line
  doesn't help. The owner must make a new one and switch the old one off. Put that at the top of
  the report, with the steps.
- Never rewrite the history yourself. Say that it is possible, and that it can't replace a new key.
- Find all places: settings, tests, examples, notebooks with their outputs, pictures, build files,
  old branches, and what is sent to a browser. A key in a web page's code is public, whatever its
  variable is called.
- The program reads secrets from the environment or from the host's own storage for them. At the
  start, it says by name which one is missing, and never goes on with a built-in one.
- An example file lists all names with empty values. The real file is in `.gitignore` before it
  exists.
- Each secret has the fewest rights and only one use. Tests and the real app have different ones.
- Don't pass a secret in an address or as an argument of a program. Others can see both.
- Check errors, debug pages and crash reports. They like to print all settings.
- Compare secrets with the function made for it, such as `hmac.compare_digest`.
- Make new random ones with the secure generator, such as `secrets` in Python, and not `random`.
- If the project has a check that looks for secrets, use it, and don't loosen it.

Stop and say so, instead of guessing, when:

- you find a real secret that is in use. Finish what is safe, and tell the owner at once in the
  report's first line
- the work can't be finished without a real key, or without switching one off. Otherwise finish the
  code and write the owner's steps. Only the owner makes or ends a real key

Say in the report where secrets were found, by file and line, which ones the owner has to replace
and in which order, and where you didn't look.

## Review

- Trigger a local configuration error with the marker. Check captured output and generated
  reports without displaying any real credentials.
- Search the files, all branches and the history for the usual forms of keys, and for long random
  texts. If you find one, name only its place.
- Start the program without each of its secrets, one after the other. It must stop and name the
  missing one.
- Give it made-up secrets that are easy to find. Then cause errors, and search the output, the
  logs, the web pages and the built files for them.
- See that Git ignores the real settings file, by making a made-up one in a throwaway copy.
- Read the owner's steps as a beginner. Making the new key has to come before switching the old one
  off, unless it is being misused now.
- Check that the report doesn't call a leaked key safe because its line is gone.
