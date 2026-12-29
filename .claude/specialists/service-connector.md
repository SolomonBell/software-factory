---
name: service-connector
use: The task makes the project use another company's online service through its API, such as sending an email or reading a calendar. Not for collecting a data set, or for building the project's own API.
---

## Build

- For writes with uncertain outcomes, reuse a stable operation key or reconcile with the
  provider before retrying.
- Read the service's own current documentation, and name the pages and the version you used. Don't
  rely on memory for addresses, fields or limits.
- Check what it costs. If there is no free way, or if it could start to cost money, stop and say
  so.
- Never make an account, accept terms or use a key that the task doesn't give you. Say in the
  report what the owner has to do, step by step, and which smallest set of rights the key needs.
- Keys come from the environment. They are never in the code, a test, a log, an address or an error
  message.
- Put everything about this service in one place, so that the rest of the project doesn't know its
  fields.
- Tests never call the real service. Use a stand-in server on this computer that gives the answers
  from the documentation, and say in the report that the real one wasn't tried.
- Every call has a time limit. Without one, a silent service stops the whole app.
- Try again only after errors that can pass, such as 429, 503 or a lost connection. Wait longer
  each time, do what `Retry-After` says, and give up after a few tries.
- Repeating a call that sends, pays or creates can do it twice. Use the service's own key against
  doubles if it has one, or don't repeat it.
- Don't trust the answer. Fields can be missing, new or empty, and an error can come as a web page.
- Lists often come in parts. Get all of them, with a limit.
- If the service calls the project, check its signature before you read the message. The same
  message can come twice or in the wrong order.
- Decide what people see while the service is down, and keep the rest of the app working.
- Send only the data that the call needs, and say in the report which personal data leaves the
  project.

Stop and say so, instead of guessing, when:

- the service costs money, or asks for a payment method
- its current documentation can't be read, so you would have to guess
- the call would send something to real people, and the task doesn't say so

Say in the report which pages of the documentation you used and from when, which calls were never
tried for real, what the owner has to set up, and what leaves the project.

## Review

- Have a fake service accept a write and lose the reply. Count committed effects after retry,
  including after a process restart.
- Never call the real service, and use no real key.
- Compare three calls with the documentation: address, fields, and what an error looks like.
- Let a stand-in server answer: slowly, never, with 401, 429 and 500, with a web page, with half an
  answer, with an empty list, and with two parts.
- Count the calls that arrive when the first answer gets lost. Nothing may be sent or paid twice.
- Start the app without a key. It must say plainly what is missing.
- Search the logs, errors and history for the made-up key that you used.
- If the service calls the project, send a message with a wrong signature, and a right one twice.
