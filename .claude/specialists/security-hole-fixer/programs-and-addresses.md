---
use: Input from strangers becomes part of a command, or of a web address that the server opens.
---

A command:

1. Look for a function of the language that does the same. Then there is no command to attack.
2. Otherwise start the program with a list of arguments, and without a shell. Search for
   `shell=True`, `os.system`, `exec` and backticks.
3. A value can still be read as an option if it starts with a dash. Put `--` before it if the
   program knows that, or refuse such values.
4. Give it a time limit and only the environment that it needs, without the project's keys.
5. Test with `; touch hole`, `$(touch hole)` and `--help` as the value, and see that nothing
   happens.

A web address:

1. If the program only needs certain hosts, keep a fixed list and compare the whole host name.
   "Ends with example.com" also fits `badexample.com`.
2. If any host is allowed, find out its number addresses, and refuse all that aren't public: this
   computer, private networks, link-local ones such as `169.254.169.254`, and the same for IPv6.
3. Connect to the address that you checked, because a second lookup of the name can give another
   one. Keep the original name for the `Host` header and for the check of the certificate, and
   never turn that check off.
4. Allow only `http` and `https`. Refuse redirects, or check each new address in the same way.
5. Limit the time and the size, and don't show the stranger the answer or the error word for word.
6. Test with `http://127.0.0.1`, `http://[::1]`, `http://2130706433`, and a page of your own test
   server that redirects to one of them.
