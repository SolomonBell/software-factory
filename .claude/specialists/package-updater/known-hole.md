---
use: The old version has a known security hole.
---

1. Find the report of the hole: its number, which versions have it, in which it is closed, and
   which part of the package it is in.
2. Look if this project uses that part, directly or through another package. Say so, but update in
   both cases.
3. If the package comes along with another one, first let the package tool update only the inner
   one, such as with `npm update NAME`, because the outer one often allows the closed version
   already. If not, update the outer one. Fix the version of the inner one by hand only if nothing
   else works, and write next to it why and until when.
4. Take the smallest step that closes the hole, if a larger one would break things. Name the larger
   one as a later task.
5. If no closed version exists: look for a setting that switches the part off, or for another
   package. Say what is still open.
6. Look for the old version everywhere: lock files, container files, copies of the code inside the
   project, a second list for the tests.
7. Check the installed version, and not only the file, and let the project's own check for known
   holes run again.
8. If strangers could have used the hole already, that is the first line of the report.
