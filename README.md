# Your customer paid. Your app never heard about it.

When a customer pays, the payment company sends your server a message, called a webhook. If your server crashes at the wrong moment, that event is lost, or handled twice.

**The fix: write the event down before you say "got it".**

## What we did

We built five ways to receive webhooks, sent each one about 2,000 payments, and broke them all in the same seven ways. This is how many payments went wrong:

| What we broke | Work first | Answer first | Check the ID first | Inbox | Inbox and compare |
|---|---|---|---|---|---|
| Events sent twice | 99 doubled | 99 doubled | 99 doubled | **0** | **0** |
| Our "got it" got lost | 99 doubled | 99 doubled | 0 | **0** | **0** |
| 5 power cuts | 8 doubled | 93 lost | 0 | **0** | **0** |
| The work got slow | 970 doubled | 0 | 970 doubled | **0** | **0** |
| 12 seconds offline | 477 lost | 478 lost | 478 lost | 456 lost | **0** |
| Our own wrong check | 408 lost | 408 lost | 408 lost | 408 lost | **0** |
| Events that always fail | 0 | 0 | 0 | **0** | **0** |

One run each. A full run with 5 repeats is next. We wrote down our [predictions](docs/faults.md) before we wrote the code, and we say where they were wrong.

**Two things to take away:**

- **Checking the ID first is not enough.** Two copies can both ask "have I seen this?" before either one is finished.
- **Even the inbox cannot save an event it never received.** If you are offline for longer than the sender keeps trying, only comparing with the sender's list finds the missing ones.

## Why events get lost

**Answer first** looks safe because it is fast. But once you say "got it", the payment company never sends that event again. If your server dies before the work is done, the only copy was in its memory.

FastAPI's background tasks work this way. So does any "reply now, finish later" code that keeps the work in memory.

**Work first** has the opposite problem. If the server dies after the work but before the answer, the payment company thinks you missed it and sends it again. The customer is credited twice. At random moments this is rare, because the gap is tiny. When we crash the server exactly there, it happens every time.

## How the inbox works

1. Check the signature.
2. Save the event in Postgres, with its ID as the key. A second copy changes nothing.
3. Say "got it".
4. A worker takes the event, does the work and marks it done, **both in one transaction**.

If the server dies at any point, either the sender tries again or the event is still in the inbox. The code is short: [the inbox](receiver/inbox.py), [the worker](receiver/worker.py) and [the comparison](receiver/compare.py).

Three details that are easy to get wrong:

- **The try is counted before the work starts.** Otherwise an event that crashes the worker is tried forever. After 8 tries it is set aside for a person to look at.
- **A worker holds an event for a limited time.** If it dies, another worker takes over.
- **A slow worker cannot save late.** If another worker has taken over, its work is rolled back.

## What it costs you

- The work happens a moment after the answer, not before it.
- After a crash, the events a worker was busy with wait until its time runs out. In our runs that took up to 11 seconds.
- You run one more process, and old events need deleting.
- If the work is an email or a call to another company, it can still happen twice. The inbox only protects work saved in the same database.
- If losing an event now and then does not matter, you don't need this.

## Try it

You need Python 3.12 or later and Docker.

```
docker compose up --detach --wait
pip install -e .[dev]
export DATABASE_URL=postgresql://postgres:postgres@127.0.0.1:5432/postgres
pytest
python -m experiment
```

The last command cuts the power 5 times for each approach. It takes a few minutes. Add `--faults long-outage` to try another fault.

## Can you trust these numbers?

- The predictions are public and older than the code: [the first ones](docs/method.md) and [the seven faults](docs/faults.md).
- Our first try had a mistake that made the results look better than they were. [What happened](docs/faults.md#a-mistake-in-the-first-attempt)
- The server is also crashed at [every named step](receiver/crash.py), one at a time, on every change.
- Zero is not proof of never. The database itself has not been crashed.
- The payment company is a fake one, and its days of retries are squeezed into seconds.

**Still to come:** events in the wrong order, and emails that go out twice.
