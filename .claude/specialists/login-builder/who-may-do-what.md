---
use: People have different rights, or things that only they may see.
---

1. Write a small table first: each kind of person, each thing, and whether they may see, change,
   create or delete it. Whatever isn't in it is forbidden.
2. Put the rule into one place that every request goes through. If somebody forgets to ask it, the
   answer must be no.
3. Ask for the thing together with its owner, in the query itself: `WHERE id = ? AND owner_id = ?`.
   Then a wrong one simply isn't found.
4. For things of others, answer 404 like for things that don't exist, if their existence is private
   too.
5. Check the rule also for lists, searches, totals, downloads, pictures and exports. They are often
   forgotten.
6. Nobody may give rights to themselves. Which fields a request can set is a fixed list, without
   `role` or `owner_id`.
7. Read the rights fresh for each request, so that taking them away works at once. If they are in a
   token, say how long an old one stays valid.
8. Test each cell of the table with real requests, also those that must fail, and without a login.
   Write the test so that a new address without a rule makes it fail.
