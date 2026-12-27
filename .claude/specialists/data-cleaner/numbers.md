---
use: A column holds numbers, amounts of money, percentages or measurements.
---

1. List the texts that aren't plain numbers, with a count: signs of money, units, `%`, spaces,
   commas, brackets as in `(50)` for minus 50, and letters such as `1.2k`.
2. Find out what comma and dot mean. `1,234` can be about a thousand or about one. A value with
   both, or with one or two digits after the sign, shows it. Decide it for each source, never
   from one row, and stop if nothing shows it.
3. Look for mixed units: two separate heaps of values, about 2.54 times apart for inches and
   centimeters or 2.2 times for kilos and pounds. A column with the unit is better proof.
4. Convert only with proof for each row. Put the unit in the column's name or in the README.
5. Decide if percentages are 0 to 1 or 0 to 100, and look for a mix of both.
6. Write the possible range of each column with the reason, such as "an age is 0 to 120". List
   each value outside, with its row, before you change any.
7. An impossible value becomes a gap and not the nearest possible number. Keep the row.
8. A far away but possible value stays. Name it in the report.
9. Money: keep cents exact, and never mix two currencies in one column.
10. Compare the sum and the average before and after. You must be able to explain each
    difference with the counts in the report.
