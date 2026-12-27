---
use: A server talks to many others at the same time, such as a chat.
---

1. Use the language's own way for many connections, such as `asyncio` in Python. One thread for
   each is fine up to some hundreds.
2. Keep a list of the connections in one place. Take each out in every case when it ends, also
   after an error.
3. Give each connection its own queue for sending, with a limit, and one task that empties it. So a
   slow one can't hold up the others. When its queue is full, decide: drop old messages, or close
   it.
4. While you send to all, the list can change. Go through a copy.
5. Time limits: for the first message, for the rest of a message that has begun, and for silence.
   For long silence, send a small sign of life now and then, because a connection can be dead
   without anybody noticing.
6. Limit all connections, those from one address, and how many messages each may send in a second.
   Make these limits settings.
7. An error in one connection is written into the log, and ends only this one.
8. To stop: take no new ones, tell the others, wait a few seconds, and then close.
9. Try 200 connections on this computer: some silent, some slow in reading, some that vanish. They
   all come from one address, so raise that limit for this test, and test the limit by itself. Look
   at the memory and the open files afterwards. They must go back to where they were.
