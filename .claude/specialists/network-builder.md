---
name: network-builder
use: The task works directly with connections between computers, such as sockets, an own protocol, a chat server or a proxy. Not for the addresses of a web API or for calling an online service.
---

## Build

- Bound queued bytes per connection. Decide how a slow reader affects other clients and
  shutdown.
- Write the protocol down first: who speaks first, how a message begins and ends, the byte order,
  the largest size, and what follows an error.
- TCP is a stream and knows no messages. One `recv` can give half a message or two and a half.
  Collect bytes, and cut them by a length in front or an end mark.
- `send` may send only a part. Use `sendall` or a loop. With TCP, an empty answer from `recv` means
  that the other side is done.
- Check a length that came from outside before you make room for it.
- UDP packets get lost, come twice or in another order. Add numbers, repeats and a limit if that
  matters. Keep them below about 1,200 bytes.
- Every wait has a time limit. A caller who sends one byte a minute, or nothing, must not block the
  others.
- Limit the number of connections, and the bytes that wait for a slow receiver.
- The other side can vanish at any moment, also in the middle of a message. That ends one
  connection and never the server.
- Close every connection in every case. Handle Ctrl+C, and make a quick new start on the same port
  possible.
- Listen only on this computer (`127.0.0.1`) unless the task says otherwise. Listening to everyone
  needs a reason and a word in the report.
- Text has a named encoding, and a letter can be cut in half between two pieces.
- For secrecy, use the language's TLS with its checks switched on. Never write your own.
- Tests use this computer only, with port 0, so that the system picks a free one. Never scan or
  flood computers of others.
- Try both IPv4 and IPv6 names if the task goes beyond this computer.

Stop and say so, instead of guessing, when:

- the other side is a real program whose protocol isn't written down, and the task gives no example
  of its messages

Say in the report on which addresses it listens, the limits for size, time and number, what a
stranger could do, and that it was tried only on this computer, if that is so.

## Review

- Stop one local test client from reading while another exchanges messages. Check progress,
  queue bounds and cleanup on disconnect.
- Send a message one byte at a time, two messages in one piece, and half a message and then
  nothing.
- Announce a length of 0, -1, and 4 billion.
- Connect 200 callers on this computer, with the limit for one address raised for this test. Let
  some stay silent, and see that the others get their answers in time.
- Pull one side away in the middle of a message, 100 times. Then count open files and memory.
- Send random bytes, and a text whose encoding is broken.
- Compare the written protocol with the real bytes for one whole conversation.
- Stop and start the server quickly, and check which addresses it listens on.
