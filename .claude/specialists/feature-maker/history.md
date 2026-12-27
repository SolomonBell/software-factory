---
use: New columns sum up the past, such as the purchases of the last 30 days.
---

1. Write down the moment of the prediction for each row. Everything in its columns must have been
   known before that moment, and that is not the same as "has an earlier date". A report about
   March may only come in April.
2. Join to each row only older entries: `time < moment`, and never `<=`, unless you know that it
   was written before.
3. For a span of time, use a window over time that leaves out its right edge, inside each group: in
   pandas, `rolling("30D", closed="left")` on the sorted times. `shift(1)` is only for "the last 5
   entries", and only if no two entries of a group have the same time. With a span of time it
   counts old values as new ones.
4. Useful spans: last value, last 7, 30 and 365 days, time since the last one, how many, and the
   change between two spans.
5. New things have no past. Leave a gap or a 0, as is true, and add a column for "is new".
6. The first months of the data have a short past. Leave them out of the training, or the model
   learns the beginning of the recording.
7. Check three rows by hand: list their past entries, and work out the value yourself.
8. Check for a leak: in a copy, change everything that wasn't known before the moment, also the row
   itself, entries at the same time, and older ones that were written down later. No column of that
   row may change.
9. The finished program must work out the same values with what it has at that moment. Use the same
   code for both.
