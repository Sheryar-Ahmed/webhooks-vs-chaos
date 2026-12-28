# Your customer paid. Your app never heard about it.

When a customer pays, the payment company sends your server a message, called a webhook. If your server crashes at the wrong moment, that event is lost, or handled twice.

**The fix: write the event down before you say "got it".**

![Two servers get the same payments and lose power at the same moments. One keeps the payments in memory and loses them. The other saves them in a database first and loses none.](media/flow.gif)

## What we did

We built five ways to receive webhooks, sent each one the same payments, and broke them all in the same seven ways. Then we did it again, five times in total.

![A table of five approaches and seven faults. Only the inbox that also compares its list with the sender's list has zero payments lost or doubled in every row.](media/results.svg)

**Two things to take away:**

- **Checking the ID first is not enough.** Two copies can both ask "have I seen this?" before either one is finished.
- **Even the inbox cannot save an event it never received.** If you are offline for longer than the sender keeps trying, only comparing with the sender's list finds the missing ones.

## Why events get lost

**Answer first** looks safe because it is fast. But once you say "got it", the payment company never sends that event again. If your server dies before the work is done, the only copy was in its memory.

FastAPI's background tasks work this way. So does any "reply now, finish later" code that keeps the work in memory.

**Work first** has the opposite problem. If the server dies after the work but before the answer, the payment company thinks you missed it and sends it again. The customer is credited twice. The gap is tiny, so this is rare, until the server stalls for a moment. In one of our runs a pause of 0.07 seconds before a power cut doubled 7 payments at once.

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

## Two problems the inbox does not solve

**Old news can arrive last.** Senders do not promise the order. We let 500 customers change their subscription three times, very quickly (average of 5 runs):

| The worker | Customers with the wrong subscription |
|---|---|
| Saves what the event says | 73 of 500 |
| Asks the payment company for the current state, then saves | 23 of 500 |
| **Locks the customer, then asks, then saves** | **0** |

Asking alone is not enough, because a slow old answer can be saved after a fast new one. [The code](receiver/subscriptions.py)

**An email cannot be unsent.** If the power goes out after the receipt is sent and before the event is marked as done, the next worker sends it again (average of 5 runs with 5 power cuts each):

| The worker | Customers who got two receipts |
|---|---|
| Sends the email | 27 of about 2,000 |
| **Sends the event ID with it, so the email service can spot a repeat** | **0** |

This only works if the email service supports it. Look for "idempotency key" in its docs. [The code](receiver/receipts.py)

## What it costs you

- The work happens a moment after the answer, not before it.
- After a crash, the events a worker was busy with wait until its time runs out. In our runs that took up to 11 seconds.
- You run one more process, and old events need deleting.
- The inbox only protects work saved in the same database. Emails need the ID trick above.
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

- We published our predictions before we wrote the code: [first experiments](docs/method.md), [seven faults](docs/faults.md), [wrong order and emails](docs/order-and-emails.md). Some were wrong, and we say which.
- All 225 runs of the final test are [in the repo](results/full-2026-12-28). [The full report](results/full-2026-12-28/report.md)
- Our first try had a mistake that made some results look better than they were. [What happened](docs/faults.md#a-mistake-in-the-first-attempt)
- The server is also crashed at [every named step](receiver/crash.py), one at a time, on every change.
- Zero is not proof of never. The database itself has not been crashed.
- The payment company is a fake one, and its days of retries are squeezed into seconds.
