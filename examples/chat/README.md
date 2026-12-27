# Example: a tiny chat on one computer

Several windows on one computer write to each other. One window runs the server, a program that
passes on the messages. Each other window is one person. What one person writes shows up for all
others, with the name.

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
- **A message can appear in the middle of what you type.** Your line is still sent whole.
- **If the port is used,** the server says so. A port is a number under which a program can be
  reached. Choose another one, and use it in every window:

  ```sh
  python examples/chat/chat.py server --port 5300
  python examples/chat/chat.py join anna --port 5300
  ```

## How it works

- **The server is in the middle.** It puts the name in front of each message, and passes it on to all
  others before it takes the next one. So all see the messages in the same order.
- **One line is one message.** Half a message can arrive, or two at once. So the server collects bytes
  until the end of a line.
- **The server waits for nobody.** Messages that somebody hasn't read yet wait for them, up to a limit.
  Whoever is over it is cut off, and the others don't notice a delay.

## The rules of the messages

With these rules, called a protocol, you could write your own program that joins this chat.

A message is one line of text in UTF-8, the usual way to turn letters into bytes. It ends with one
line feed (byte 10). The line feed doesn't count in these sizes:

- A line to the server has at most 1000 bytes. `SAY` and the space take 4 of them, so your text can
  have 996 bytes. An `ü` takes 2 bytes, and an emoji 4 or more.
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

**After any error,** the server sends `ERROR` and the reason, and ends only this connection. The
others see `LEFT` if the person was in. Nothing of the wrong line is passed on.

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

Two things end without an `ERROR`:

- **Somebody vanishes,** also in the middle of a line. The unfinished line is dropped, and the others
  see `LEFT`.
- **Somebody doesn't read.** If more than 256 KB wait for them, the server cuts them off, and the
  others see `LEFT`.

## Only on this computer

The server listens on the address `127.0.0.1`. Every computer uses it for itself, so no other
computer can reach the chat, and there is no option to change that. A chat for others would need at
least encrypted connections (TLS), accounts, limits on how much one person may send, and somebody who
looks after it.

## What it does not do

- **Keep messages secret, or check who somebody is.** Other people and programs on the same computer can
  read along, and use any free name.
- **Save messages.** You see only what is written while you are in, and not who was there before you.
- **Tell you that a message arrived.** If a connection breaks, a message that was sent just before
  can be lost.
- **Wait for you for ever.** If your terminal is paused, for example with Ctrl+S, and a lot is
  written meanwhile, you are cut off.
- **Slow anybody down.** Somebody who sends very fast can make slow readers drop out.
- **Show every character.** Characters that could change the colours, clear the window or turn the
  direction of the text are replaced. Some emojis are made of several and fall apart.

It was tried on Linux with Python 3.11, 3.12 and 3.13, by tests with up to 100 people at once.
Windows and Mac weren't tried.
