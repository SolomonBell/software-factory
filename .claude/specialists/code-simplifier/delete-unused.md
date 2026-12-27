---
use: Code, files or settings that nothing uses should go.
---

1. For each thing, search the whole project for its name, and also for parts of it, because a name
   can be put together while the program runs: `getattr`, templates, settings, workflows, web
   addresses, the package's list of commands.
2. Look for callers outside the project: a public function of a package, an address of a server, a
   file that others download. If there may be some, it stays, unless the task names it.
3. Read in the history why it came. A part for "later" can go. A repair for a rare case can't.
4. Delete it together with the tests, guides, settings and packages that serve only this part.
5. Delete in small steps, and run all tests after each. Then start the program and use it, because
   tests may not load every part.
6. Search again afterwards: the first deletion often leaves something else unused.
7. Don't keep it as a comment. The history has it.
