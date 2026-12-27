---
use: A request creates, sends, books or pays something, or changes a number such as a stock.
---

1. Let the caller send a key of its own with each such request, such as `Idempotency-Key`. Save it
   with a hash of the content and with the answer, and with a rule in the database that it is there
   only once for each caller.
2. If the same key comes again, give the saved answer and do nothing. With the same key and other
   content, answer 422.
3. Save the key and the change in one transaction. Otherwise a crash between them makes it happen
   twice or never.
4. Two requests with the same key at the same moment: the second one waits or gets 409.
5. Change a number in one step with a condition, such as `UPDATE stock SET n = n - 1 WHERE id = ?
   AND n >= 1`, and look how many rows changed. Never read it, calculate and write it back.
6. Several rows: change them in a fixed order, so that two requests don't wait for each other
   forever.
7. Sending an email or calling another service can't be undone by the database. Save it as a job in
   the same transaction, with one fixed key that goes to the other service on every try, and do it
   afterwards. If the service knows no such key, note "started" before the call, and don't repeat a
   started job by yourself. A person has to look at it.
8. Test: send the same request twice, twenty different ones at the same moment for the last three
   things in stock, and stop the server between two steps.
