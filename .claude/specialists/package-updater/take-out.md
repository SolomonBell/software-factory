---
use: A package should go, because it isn't needed or for a small thing only.
---

1. Search for its import, which can have another name than the package, for its commands in scripts
   and on GitHub, for settings files, and for add-ons that other tools load by name.
2. See what else needs it: `pip show NAME` lists it under "Required-by", and `npm ls NAME` shows
   the way to it. If another package needs it, only its own line goes.
3. Look at what the language can do today by itself.
4. If you write a replacement, first collect what the project really uses of the package, with odd
   cases. Compare old and new with the same inputs, and then take the package out.
5. Don't replace a package for dates, encryption, or reading file formats with a few lines of your
   own. The hard cases come later.
6. Take it out with the package tool. Look in the lock file at what went with it.
7. Install from nothing in a new environment, start the program and use it, and run all tests.
