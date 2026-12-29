---
name: data-collector
use: The task gets data from outside the project, such as from a public API, a web page or a download, and saves it. Not for cleaning it, or for an app that talks to a service while people use it.
---

## Build

- Save a resume cursor only after its page is durable. Detect repeated cursors and bound the
  number of requests.
- Read the source's license, terms and `robots.txt` first. If they forbid the use, or if it costs
  money, stop and say so. Prefer an official download or API to reading web pages.
- Never collect private details about people unless the owner asked for exactly that.
- Send a key only to the service that it belongs to, in a header if possible, and never on to
  another address after a redirect. It comes from the environment, and never lands in the code, the
  log or a saved address. Send no other private data.
- Save what came back exactly as it came, with the address, the time and a checksum. Turn it into a
  table in a second step, so that nothing has to be fetched twice.
- Be slow and polite: one request at a time, a pause between them, a time limit for each. For the
  answers 429 and 503, wait as long as `Retry-After` says, or longer after each try if it is
  missing. After a few tries, or if the wait is too long, stop, keep what is there and say so.
- Test with one page first. Only then get everything.
- Follow the pages to the end, and compare the number of rows with the total that the source names.
- A page with an error text can still come with the answer 200. Check that the content is what you
  expect before you save it.
- After a stop, go on where it ended. Rows that come twice are recognized by their id.
- Write a new file under another name, and rename it when it is complete. Half a file never
  replaces a good one.
- Tests use small saved answers and never the internet.
- Being allowed to load data isn't being allowed to pass it on. Put it in the repo only if the
  license allows that and it is small. Otherwise keep it out of git, and add only the program and
  the note.
- Note next to the data where it is from, when, how much, and under which license.

Stop and say so, instead of guessing, when:

- the terms forbid it, or they are unclear and the data would be passed on
- it costs money, or it needs an account or a key that the task doesn't give you
- the source blocks the program. Never get around that, for example with another name or many
  addresses

Say in the report the source, the date, the license, how many rows came and how many the source
names, what is missing and why, and how to go on or repeat it.

## Review

- Replay two saved pages with a shared boundary row, then repeat the last cursor. Verify unique
  records and a finite stop.
- Read the license and the terms yourself. Compare them with the note, and with the data that is in
  the commits.
- Run it with a small limit. Count the requests and the time between them.
- In a throwaway copy, answer with an error page, an empty list, half an answer, a slow answer and
  429. What was saved before must stay good.
- Stop it in the middle and start it again. Nothing may be missing or twice.
- Compare five rows with the source by eye.
- Search the code, the log and the data for keys and private details.
