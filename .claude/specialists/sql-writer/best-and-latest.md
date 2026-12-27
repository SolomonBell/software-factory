---
use: The question asks for the latest, the largest or the first few in each group.
---

1. Say what happens with ties: show all, or pick one by a fixed rule. The task or the report must
   say it.
2. One for each group: `ROW_NUMBER() OVER (PARTITION BY group ORDER BY value DESC, id)`, and then
   keep number 1 in a query around it. All ties: `RANK() OVER (PARTITION BY group ORDER BY value
   DESC)`, without the unique column, because with it there are no ties.
3. Where gaps are sorted differs between databases. Write `value IS NULL` as the first part of the
   order, or leave gaps out on purpose.
4. Don't pick other columns next to `MAX(value)` in a group. Most databases refuse it, and others
   may take them from any row.
5. Groups without any row are missing. Join from the list of groups if they should be shown.
6. A share of the whole: `SUM(value) * 1.0 / SUM(SUM(value)) OVER ()`. Multiply before you divide,
   or whole numbers give 0. Look out for a total of 0.
7. Test with a group that has a tie at the top, one with only one row, and one whose values are all
   gaps.
