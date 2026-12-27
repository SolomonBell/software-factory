---
use: It worked earlier, and a change since then broke it.
---

1. Find one version in which it surely works, by trying it, and one in which it doesn't.
2. Write a small script that ends with 0 if all is well, with 1 if the problem is there, and with
   125 if this version can't be tried, for example because it doesn't start. It must look for this
   problem only, and not for any error.
3. Do it in a throwaway copy with an environment of its own. Otherwise the check may load the code
   of the original folder in silence, for example after `pip install -e`. Let the script print from
   where it loads the code. Then: `git bisect start BAD GOOD`, `git bisect run ../check.sh`, and
   `git bisect reset` at the end. The script lies outside the copy, because the old versions don't
   have it.
4. If the packages changed too, install those of each version, or the search finds the wrong
   change.
5. Read the change that it names, and say why it breaks this. If you can't say it, the search went
   wrong: try the version before it and that one again by hand.
6. If no change in the project did it, look at what lies around it: packages without a fixed
   version, the language, the system, data, a service, the date.
7. Repair the cause, and keep what the change was made for. Undoing it whole is right only if the
   task says so.
