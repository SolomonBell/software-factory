# Example: a tiny chat on one computer

Several windows on one computer write to each other. One window runs the server, a program that
passes on the messages. Each other window is one person. What one person writes shows up for all
others, with the name.

It was built with the help of the network builder and the parallel code builder, two of the
factory's [specialists](../../docs/specialists.md#the-list).

## Do it yourself

You need Python 3.11 or newer, and nothing else. Open three terminal windows, and go to the main
folder of this repo in each one.

1. In the first window, start the server:

   ```sh
   python examples/chat/chat.py server
   ```

2. In the second window, anna joins:

   ```sh
   python examples/chat/chat.py join anna
   ```

3. In the third window, bob joins:

   ```sh
   python examples/chat/chat.py join bob
   ```

Now write a line in anna's or bob's window, and press Enter. If anna writes "Hello bob!" and leaves
later, bob sees this:

```text
* You are in, bob. Write a line and press Enter. Ctrl+C ends it.
anna: Hello bob!
* anna has left
```

- **To leave,** press Ctrl+C in your window. Ctrl+D works too (on Windows, Ctrl+Z and then Enter).
- **To end the server,** press Ctrl+C in its window. Then the programs of all people end too.
- **Pressing Ctrl+C several times** does the same as pressing it once.
- **A message can appear in the middle of what you type.** It only looks untidy. Your line is still
  sent whole.
- **If the port is used,** the server says so. A port is a number under which a program can be
  reached. Choose another one, and use it in every window. The first command is for the server's
  window, and the second one for anna's:

  ```sh
  python examples/chat/chat.py server --port 5300
  python examples/chat/chat.py join anna --port 5300
  ```

## How it works

1. **The server is in the middle.** Nobody is connected to anybody else directly. The server gets
   each message, puts the name in front, and passes it on to all others.
2. **One line is one message.** A connection carries only a row of bytes. Half a message can arrive,
   or two at once. So the server collects bytes until the end of a line, and only then reads them.
3. **One order for all.** The server does one thing at a time, and passes on each message to
   everybody before it takes the next one. So all see the messages in the same order.
4. **The server waits for nobody.** Each person has their own waiting place for messages that they
   haven't read yet. It has a limit. Whoever is over it is cut off, and the others don't notice a
   delay.
5. **Your window does two things at once.** One part waits for what you type, and the other one for
   what the server sends.

## The rules of the messages

Such rules are called a protocol. With them, you could write your own program that joins this chat.

A message is one line of text in UTF-8, the usual way to turn letters into bytes. It ends with one
line feed (byte 10). The line feed doesn't count in these sizes:

- A line to the server has at most 1000 bytes. `SAY` and the space take 4 of them, so your text can
  have 996 bytes. That is 996 plain letters. An `ü` takes 2 bytes, and an emoji 4 or more.
- A line from the server has at most 1100 bytes, because it adds a name.

| Who | Line | What it means |
| --- | --- | --- |
| Person | `HELLO 1 anna` | Always the first line. 1 is the version of these rules |
| Server | `WELCOME 1` | You are in |
| Person | `SAY hello` | A message to all others. It needs at least one character |
| Server | `MSG anna hello` | Anna wrote "hello". She doesn't get it back herself |
| Server | `JOIN anna` | Anna has come |
| Server | `LEFT anna` | Anna has left, or her connection broke |
| Server | `ERROR name-taken` | Something was wrong, and this is the reason |

**Names** have 1 to 20 letters, digits, `_` or `-`. `Anna` and `anna` count as the same name. When
somebody has left, their name is free again.

**After any error,** the same thing follows. The server sends `ERROR` and the reason, and ends only
this connection. The others see `LEFT` if the person was in. Nothing of the wrong line is passed on,
but the complete lines before it are.

| Reason | When |
| --- | --- |
| `too-long` | A line to the server has more than 1000 bytes |
| `letters` | A line isn't UTF-8 |
| `unknown` | A line is none of the above, or a `SAY` is empty |
| `version` | The number after `HELLO` isn't 1 |
| `name` | The name breaks the rule for names |
| `name-taken` | Somebody with this name is in |
| `full` | There are more than 150 connections |
| `too-slow` | No complete `HELLO` came within 10 seconds |

The program `join` checks your lines first. If one is too long, it says so, and you stay in.

Two things end without an `ERROR`:

- **Somebody vanishes,** also in the middle of a line. The unfinished line is dropped, and the others
  see `LEFT`.
- **Somebody doesn't read.** If more than 256 KB wait for them, the server cuts them off, and the
  others see `LEFT`. An `ERROR` would only wait behind all the rest.

## Only on this computer

The server listens on the address `127.0.0.1`. Every computer uses it for itself, so no other
computer can reach the chat. There is no option to change that, because the chat has no passwords and
no secrecy. Whoever could reach it could read along, and use any name that is free. Other people and
programs on the same computer can do that.

A chat for others would need at least:

- encrypted connections (TLS), so that nobody on the way can read along
- accounts, so that nobody can use the name of somebody else
- limits on how much one person may send
- somebody who looks after it

## What it does not do

- **Keep messages secret.** They aren't encrypted.
- **Save messages.** After you close the windows, they are gone.
- **Check who somebody is.** Anybody can take any free name.
- **Show older messages.** You see only what is written while you are in. It doesn't show either who
  was there before you.
- **Tell you that a message arrived.** If a connection breaks, a message that was sent just before
  can be lost.
- **Wait for you for ever.** If your terminal is paused, for example with Ctrl+S, and a lot is
  written meanwhile, you are cut off.
- **Slow anybody down.** Somebody who sends very fast can make slow readers drop out.
- **Show every character.** Characters that could change the colours, clear the window or turn the
  direction of the text are replaced. Some emojis are made of several and fall apart.

It was tried on Linux with Python 3.11, 3.12 and 3.13, by tests with up to 100 people at once.
Windows and Mac weren't tried.
