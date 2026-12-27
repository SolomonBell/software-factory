---
use: A real secret was in the code, a log, a message or a public place.
---

1. Find out what it opens and who could have seen it, without using it: since which commit, in a
   public or private repo, in which copies, logs and built files.
2. Write the owner's steps in this order: make a new key with the fewest rights, put it where the
   program reads it, start the program with it, see that it works, and then switch the old one off.
   If it is being misused now, switch the old one off first.
3. A key that encrypts saved data is different, because without it the data is lost. First read all
   data with the old key and save it with the new one, check that it can be read, and only then
   remove the old key. Who has an old copy of the data and the old key can still read that copy.
   Say so.
4. Name the page where each step is done, and what they will see there. Write it for somebody who
   has never done it.
5. Let the owner look at the service's own list of uses for something strange since the leak.
6. Take the secret out of the code, and let the program read it from the environment. Look for the
   same one in other files and branches.
7. Say that it stays in the history. For a key that a service has switched off, this no longer
   matters. The history is only rewritten if the owner wants that.
8. Add what would have found it: the project's secret check in the tests on GitHub, and an entry in
   `.gitignore`.
9. Never write the secret into the report, the commit or a test, not even in part.
