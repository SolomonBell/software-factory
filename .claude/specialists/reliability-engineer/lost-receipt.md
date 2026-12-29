---
use: A worker may die between a write and its acknowledgment.
---

1. Use a temporary store that tracks calls separately from committed operations. Seed operation
   A for task 7.
2. Have the store commit A and drop the response. Terminate the worker before it records a
   receipt.
3. Start a fresh worker with only durable state. It should find A and record its receipt once. A
   second restart should leave that count unchanged.
4. Repeat with an unrelated operation B for task 8 and with lookup unavailable. B cannot prove A
   succeeded. If safe replay is impossible, expect an explicit unresolved result.
