# Your customer paid. Your app never heard about it.

When a customer pays, the payment company sends your server a message, called a webhook. If your server crashes at the wrong moment, that event is lost, or handled twice.

**The fix: write the event down before you say "got it".**

## What we did

We built three common ways to receive webhooks, sent each one about 2,000 payments, and cut the power 5 times while they were coming in.

| How the server handles a payment | Lost | Credited twice |
|---|---|---|
| **Answer first.** Say "got it", then do the work in the background | **94 to 108** | 0 |
| **Work first.** Do the work, then say "got it" | 0 | 0 to 1 |
| **Inbox.** Save the event, say "got it", then do the work | **0** | **0** |

Lowest and highest of 3 runs. We [predicted](docs/method.md) about 100 lost before the first run.

## Why events get lost

**Answer first** looks safe because it is fast. But once you say "got it", the payment company never sends that event again. If your server dies before the work is done, the only copy was in its memory.

FastAPI's background tasks work this way. So does any "reply now, finish later" code that keeps the work in memory.

**Work first** has the opposite problem. If the server dies after the work but before the answer, the payment company thinks you missed it and sends it again. The customer is credited twice. At random moments this is rare, because the gap is tiny. When we crash the server exactly there, it happens every time.

## How the inbox works

1. Check the signature.
2. Save the event in Postgres, with its ID as the key. A second copy changes nothing.
3. Say "got it".
4. A worker takes the event, does the work and marks it done, **both in one transaction**.

If the server dies at any point, either the sender tries again or the event is still in the inbox. The code is short: [the inbox](receiver/inbox.py) and [the worker](receiver/worker.py).

Three details that are easy to get wrong:

- **The try is counted before the work starts.** Otherwise an event that crashes the worker is tried forever. After 8 tries it is set aside for a person to look at.
- **A worker holds an event for a limited time.** If it dies, another worker takes over.
- **A slow worker cannot save late.** If another worker has taken over, its work is rolled back.

## What it costs you

- The work happens a moment after the answer, not before it.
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

The last command takes about 90 seconds and prints the table for one run.

## Can you trust these numbers?

- The [predictions](docs/method.md) were the first commit, before any code had run.
- The server is also crashed at [every named step](receiver/crash.py), one at a time, on every change.
- Zero lost in 15 power cuts is not proof of never. The database itself has not been crashed yet.
- The payment company is a fake one, and its retries are squeezed into about a minute.

**Still to come:** checking the event ID first, long outages, events in the wrong order, and emails that go out twice.
