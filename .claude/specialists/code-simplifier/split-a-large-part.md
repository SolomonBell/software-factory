---
use: A function or file is too long, or does several jobs.
---

1. Write one sentence about what it does. Each "and" in it is a place where it may be split.
2. Before you cut, save the results of the old version for at least 20 inputs, with mistakes among
   them. Compare after each step.
3. Split by job and not by length: read the input, decide, write the output. The part that decides
   needs no files or internet, and is then easy to test.
4. Take out one piece at a time, first without any change to its lines. If it needs more than about
   four values from around it, the cut is probably at the wrong place.
5. Give the piece a name that says what comes out. If the only good name is "part 2" or "helper",
   don't split there.
6. A deep nest of conditions: handle the special cases first and leave early. Then the normal case
   stands alone.
7. When a file is split, look for circular imports, and for other files, guides and tests that name
   the old place.
8. Read it from the top as a newcomer. If you have to jump back and forth more than before, undo
   it.
