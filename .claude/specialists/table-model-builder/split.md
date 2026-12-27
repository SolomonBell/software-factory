---
use: The data has groups, dates or few rows, so it isn't clear how to split it fairly.
---

1. Ask how the model will be used, and copy that: new people, a new place, or next month.
2. Rows of the same person, thing or place: if the model will meet new ones, split by group, so
   that each group is on one side only. Look for hidden groups too, such as copies with small
   changes. If it will predict later rows of the ones that it knows, split only by time, because
   then it may rightly know them.
3. Time: train on the earlier part and test on the later one. If the answer is only known some days
   later, leave a gap of that length between them.
4. If nothing else forbids it, keep the share of each answer about equal in both parts.
5. The same rules hold for each split inside the training part. If the model will meet new groups,
   cross-validation that ignores them gives a score that is too good.
6. Few rows, under about 1,000: cross-validation repeated with several seeds says more than one
   small part. Still keep some rows for one final test, if you can.
7. Put the test rows away before you look at the data closely, and write down their ids.
8. Check it by code: no row on both sides, no group on both sides if you split by group, and no
   training date after the first test date if you split by time.
