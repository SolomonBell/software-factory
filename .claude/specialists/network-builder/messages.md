---
use: The task needs a protocol, or messages get mixed up, cut off or lost.
---

1. Choose how a message ends: a line end, if no message can hold one; otherwise its length in
   front, such as 4 bytes, highest byte first.
2. Write one function that reads exactly n bytes, in a loop, and gives an error if the connection
   ends before that. An end before the first byte of a message is a normal end.
3. Check the length against the largest size before you read or make room.
4. Send with `sendall`. If several workers send on one connection, only one at a time, or their
   bytes get mixed.
5. Begin each conversation with the version of the protocol, and say what happens with an unknown
   one or an unknown kind of message.
6. Turn bytes into text only when the message is complete.
7. If answers can come in another order than the questions, give each question a number.
8. Lost connection: the sender doesn't know if the last message arrived. Say in the protocol what
   happens then: an answer for each message, and a number so that the other side notices a double.
9. Try it with a small helper that passes everything on in pieces of 1 byte, and with one that
   joins messages. Do the same test with the longest message, an empty one and one that is too
   long.
