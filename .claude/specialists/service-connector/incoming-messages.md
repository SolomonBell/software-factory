---
use: The service calls the project when something happens, often called a webhook.
---

1. Take the raw bytes of the message before anything reads or changes them. Work out the signature
   over these, as the documentation says, and compare with the function made for it.
2. Refuse old messages, if the service signs the time: usually after five minutes.
3. Only then read the content. If the signature is missing or wrong, answer 400 or 401 and do
   nothing.
4. The same message can come several times. Save its id with a rule that it is there only once, in
   the same transaction as what it changes. If its work is long, save the message as a job in that
   transaction, so that a crash can't lose it. For an id that is saved already, answer 200.
5. Messages can come in the wrong order. Compare the time or version in them, or ask the service
   how things stand now, instead of trusting the last message.
6. Answer as soon as this is saved, and let a worker do the jobs, also those that a crash has left.
   If the answer takes long, the service thinks that it failed and sends the message again.
7. Answer with an error only if a later try could help. For a kind of message that you don't know,
   answer that all is well.
8. Test: a right signature, a wrong one, one changed letter in the body, the same message twice,
   two in the wrong order, an old one, and an unknown kind.
9. Say in the report which address the owner has to give to the service, and where its secret goes.
