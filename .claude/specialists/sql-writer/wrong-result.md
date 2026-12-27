---
use: A query exists already, and its numbers are wrong.
---

1. Find one single case that is wrong, such as one customer in one month, and work out the right
   answer by hand from the rows.
2. Run the query for this case alone, and take it apart: only the first table, then add one join
   after the other. Count the rows each time.
3. The step at which the number of rows grows although it shouldn't is a double match. Where it
   falls, a join or a condition throws rows away.
4. Never hide doubles with `DISTINCT` or by dividing. Find out where they come from.
5. Look at gaps in the columns that join or compare, at different upper and lower case, spaces, and
   at numbers that are saved as text.
6. Look at the edges of the time span, and at the time zone.
7. Repair the cause, and then compare the old and the new result for all cases. Explain why each
   group of differences is right.
8. If others used the wrong numbers, say so in the report, with since when they were wrong if you
   can tell.
