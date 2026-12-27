---
use: An address gives a list that can be long, or that can be searched and sorted.
---

1. Set how many entries come if nobody says it, and the largest number that can be asked for.
2. Sort by the wanted column and then by a unique one. Without that, entries come twice or never.
3. If entries are added while somebody turns the pages, "skip 100" shifts everything. Give the last
   entry's sort value and its id as a mark, and ask for what comes after it. With `ORDER BY created
   DESC, id DESC` that is `(created, id) < (?, ?)`, and with both upwards it is `>`. The short form
   doesn't work if the two go in different directions, or if `created` can be empty. Then write the
   condition out, or sort by a value that replaces the gap.
4. The mark is for the program only. Check it like all input, and it never replaces the check of
   who may see what.
5. Allow sorting and filtering only by columns from a fixed list.
6. Show only what this caller may see, in the query itself. The total must not betray how many
   hidden entries there are.
7. An empty list is a normal answer: 200 with an empty list, and not 404.
8. Load what belongs to the entries together, and not with one query for each.
9. Test with nothing, one, exactly one full page, one more than that, many entries with the same
   sort value, and some with an empty one, in both directions. Go through all pages while entries
   are added and deleted.
