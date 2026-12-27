---
use: A column holds dates or times.
---

1. List every format in the column, with a count and an example for each. `2026-03-04`,
   `3/4/26`, `4 Mar 2026` and a bare number such as `46085` can stand in one column.
2. For each format with slashes, dots or dashes, try every order that it could have: day first,
   month first and, if the year has two digits, the year in front as in `26/03/04`. For each order,
   count how many rows are a real date in it.
3. Do that for each source on its own, if a column says where a row comes from. Two sources can
   use a different order.
4. The order is known if it reads all rows or all but a few, and each other order fails on many
   more. The few are gaps, each with its own line in the report. One odd row can't prove an order,
   and it must not change how the other rows are read.
5. If two orders read about as many rows, the order is not known. Look for other proof: rows that
   are sorted by time, a second date in the same row, or years that only make sense in one order.
   Without proof, stop, or leave these dates empty and list them, if the task allows gaps.
6. Read each format with its own exact pattern, one after the other. Don't use a function that
   guesses, because it can switch the order from row to row.
7. A bare number can be a spreadsheet's count of days. Read it so only if the result fits the
   other dates. Excel counts from 1899-12-30, and some old Mac files start 1,462 days later.
8. With two digits for the year, say which century you take, and check that no date lies in
   the future if it can't.
9. For times, find out the time zone. If nobody says it, write that in the report and don't
   convert.
10. Write dates as `YYYY-MM-DD`. Count how many were read by each pattern, and how many by none.
11. Check the result: the first and last date, dates in the future, an end before its start,
    and a pile on one day such as January 1, which often means "unknown".
