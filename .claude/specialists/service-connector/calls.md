---
use: The project calls the service.
---

1. Write a small client with one function for each thing that the project needs. It takes and gives
   the project's own words, and nothing else knows the service's fields.
2. Set two time limits: for connecting and for the answer. Many libraries wait forever if you set
   none.
3. Sort the answers into four kinds: fine; the call is wrong, such as 400 or 404; the key is wrong,
   401 or 403; try later, 429, 5xx or no answer. Only the last kind is worth another try.
4. For another try: wait 1, 2, 4 seconds and so on, with a bit of chance added, at most about five
   times, and with a limit for the whole time. `Retry-After` can be a number of seconds or a date.
5. "No answer" doesn't mean that nothing happened, and it may still happen later. For a call that
   sends, pays or creates, make one key against doubles, save it before the first try, and use the
   same one for every try. If the service has no such key, never repeat the call by yourself.
   Asking the service can show that it happened, but not that it won't. If it stays unclear, mark
   it as unclear for a person.
6. Check that the answer has what you need, with a clear error that names the field. Don't stop
   because of a field that you don't know.
7. Follow the pages of a list to the end, by the mark that the service gives, and with a largest
   number of pages.
8. Write into the log: which call, how long, which status. Never the key, the whole address with
   its parameters, or people's data.
9. Build the stand-in server for the tests from the examples in the documentation. Let it give each
   of the four kinds, a slow answer and half of one.
