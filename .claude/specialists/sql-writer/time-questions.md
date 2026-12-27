---
use: The question is about days, weeks, months or changes over time.
---

1. Find out how the moments are saved: with a time zone, in UTC, or as text. Look at the earliest,
   the latest and three in between.
2. Decide in which time zone a day begins, and change the moment into it before you cut it to a
   day. At the days when clocks change, a day has 23 or 25 hours.
3. A span is `>= start AND < end`, where `end` is the first moment that no longer belongs to it.
4. Days without rows are missing from the result. If they should show as 0, make a list of all days
   first and join the numbers to it from the left. With groups, first pair every day with every
   group.
5. The first and the last month are often not complete. Leave them out of comparisons, or say so.
6. "Compared with the month before": use `LAG` only after step 4, or a missing month gets skipped
   in silence. With groups, `LAG` and moving values need `PARTITION BY` the group.
7. "The last 7 days" as a moving value needs every day in the list, and `ROWS BETWEEN 6 PRECEDING
   AND CURRENT ROW`.
8. Weeks: say on which day they begin. Week 1 can begin in the old year, so never put a week's
   number with the calendar year together.
9. Test with a row exactly at midnight, one on the last day of a month, and one on a day when
   clocks change.
