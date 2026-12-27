---
use: A column holds names or a small set of kinds, spelled in several ways.
---

1. List every different value with its count, from the rarest up. Mistakes are mostly rare.
2. First repair what nobody can see. Cut spaces at the ends, turn double and special spaces into
   one normal space, and save letters such as é, which can be stored in two ways, all in one way
   (`unicodedata.normalize("NFC", text)` in Python).
3. Compare without upper and lower case. For people, places and brands keep the spelling that
   is most common, and don't make capital letters by a rule: that breaks "McDonald" and "USA".
4. Write the joined spellings as a list in the code or in a file, old on the left, new on the
   right. Don't join by likeness alone: "Austria" and "Australia" are close.
5. Join only what surely means the same. "NY" can be the state or the city. If it isn't clear,
   leave it and name it in the report.
6. A new value that isn't in your list stays as it is, and the report names it. Empty it only if
   the task gives a closed list that it must fit.
7. If the project has an official list, such as country codes, check against it.
8. Yes and no: list all forms (`Y`, `yes`, `1`, `true`, `x`). An empty cell isn't "no", unless
   something says so.
9. Count again afterwards. The rows for each kind must add up to all rows.
