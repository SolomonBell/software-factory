---
use: The data comes from an API, a server that answers programs.
---

1. Read its page about limits, parts of a list, and errors. Note the version, and send it if the
   API asks for that.
2. Send a name for the program with each request, without private details.
3. Get one page, save it, and look at every field before you write more: types, gaps, time zone,
   and whether numbers come as text.
4. Follow the parts by the mark or link that the answer gives. If there are only page numbers, sort
   by something that doesn't change, because new entries shift the pages.
5. End when the API says so. An empty page isn't always the end, and a page that comes twice means
   that something is wrong.
6. Some APIs give at most a fixed number, such as 10,000, whatever you ask for. Then split the
   question, such as by month, and check that the parts add up.
7. Save after each part where you are, together with the part itself. After a stop, go on from
   there.
8. For a later update, ask only for what changed since the last time, with a little overlap, and
   join by the id. Entries that were deleted don't show up by this.
9. At the end, compare the number of different ids with the total that the API names.
