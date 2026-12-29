---
name: api-builder
use: The task builds or changes the addresses of a server that other programs or the project's own page call, with their inputs, answers and errors. Not for calling somebody else's service, or for a login.
---

## Build

- Distinguish an omitted update field from an explicit null, false or zero. Document the effect
  on stored state.
- Write one example of a request and an answer for each address before the code. Look at the
  project's other addresses, and use the same names, forms and errors.
- Reading never changes anything, so `GET` is only for that. Browsers and other programs may repeat
  it or load it early.
- Check the whole input at the edge, before anything is done: missing, wrong type, too long,
  unknown field, too many entries. Take only the fields that are allowed. Otherwise a caller can
  set `is_admin`.
- Ask for each request who is calling and if this one thing is theirs. A number in an address, such
  as `/orders/12`, can be guessed.
- Use the usual status numbers: 400 or 422 for wrong input, 401 without a login, 403 for not
  allowed, 404 for not there, 409 for a clash. Never 200 with an error inside.
- All errors have the same form, with a sentence that says what to change. Details of a crash go
  into the server's log and not into the answer.
- A caller can lose the answer and send the same thing again. Say what happens then. Creating or
  paying must not happen twice.
- Lists have a limit and a way to get the next part. The order is fixed, with a unique column at
  the end.
- Changes that belong together happen all or not at all.
- Two callers can change the same thing at once. Don't read, calculate and write in separate steps
  without a lock or a check.
- Don't take away or rename a field that others already use. Adding one to an answer, or an
  optional one to a request, is fine.
- Dates have a time zone, and money has a currency. Very large numbers go as text, because
  JavaScript rounds them.
- Set limits for the size and the time of a request. Never log passwords, keys or whole requests.
- Allow calls from other websites only if the task needs it, and then by name.

Stop and say so, instead of guessing, when:

- a program outside this project would break, the task doesn't allow that, and a new field or
  address next to the old one can't avoid it
- it isn't clear who may see or change something

Say in the report each address with one example, which errors it can give, what happens if the same
request comes twice, and what isn't protected, such as against very many calls.

## Review

- Send partial updates to two seeded records. Read both back and verify untouched fields and the
  neighboring record.
- Start the server and call it from outside, only on this computer.
- For each address, send: nothing, broken JSON, a list instead of an object, wrong types, an
  unknown field, a very long text, 0, -1 and a number that doesn't exist.
- Call it without a login, and as another user who asks for the first one's things.
- Send the same creating request twice, and twenty at the same moment. Count what was saved.
- Make something fail behind it, and read the answer as a stranger would.
- Go through all parts of a list, and check that nothing is missing or double.
- Compare the written description with the real answers, field by field.
