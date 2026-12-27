---
use: A column holds dates or times.
---

1. List every format in the column, with a count and an example for each. `2026-03-04`,
   `3/4/26`, `4 Mar 2026` and a bare number such as `46085` can stand in one column.
2. For each format with slashes, dots or dashes, first see if the year may stand in front, as in
   `26/03/04`. Then count the rows that are a real date only as day first, and those that are one
   only as month first. `31/02/2024` is neither, so it shows nothing.
3. Do that for each source on its own, if a column says where a row comes from. Two sources can
   use a different order, and then both counts are above zero.
4. If only one of the two happens in a source, or a few rows stand against very many, that shows
   the order. The few are gaps, each with its own line in the report. They must not change how the
   other rows are read.
5. If neither happens, or both happen often, the order is not known. Look for other proof, such as
   rows that are sorted by time, or a second date in the same row. Without proof, stop, or leave
   these dates empty and list them, if the task allows gaps.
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
