---
use: New columns sum up the past, such as the purchases of the last 30 days.
---

1. Write down the moment of the prediction for each row. Everything in its columns must have been
   known before that moment, and that is not the same as "has an earlier date". A report about
   March may only come in April.
2. Join to each row only older entries: `time < moment`, and never `<=`, unless you know that it
   was written before.
3. Sort first by thing and time. In pandas, `shift(1)` before `rolling` or `expanding` keeps the
   row's own value out. Do it inside each group.
4. Useful spans: last value, last 7, 30 and 365 days, time since the last one, how many, and the
   change between two spans.
5. New things have no past. Leave a gap or a 0, as is true, and add a column for "is new".
6. The first months of the data have a short past. Leave them out of the training, or the model
   learns the beginning of the recording.
7. Check three rows by hand: list their past entries, and work out the value yourself.
8. Check for a leak: change all entries after the moment in a copy. No column of that row may
   change.
9. The finished program must work out the same values with what it has at that moment. Use the same
   code for both.
