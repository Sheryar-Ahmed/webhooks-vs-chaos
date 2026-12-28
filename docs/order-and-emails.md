# Wrong order and double emails: predictions and rules

Written on 2026-12-28, before the code for these runs existed. Both tests use only the inbox, because the question is what the worker does with an event after it is safely saved.

## Events in the wrong order

A customer changes their subscription, and the payment company sends an event with the new number of seats. Senders do not promise the order, so an old change can arrive after a new one.

**The test:** 500 customers each make 3 changes within 0.1 seconds. 5% of first tries never arrive, so those events come again 0.25 seconds later. At the end, we count the customers whose saved seats differ from the payment company's.

| The worker | Customers with the wrong seats, of 500 |
|---|---|
| Saves what the event says | about 140 (between 125 and 160) |
| Asks the payment company for the current seats, then saves | about 25 (between 10 and 40) |
| Locks the customer first, then asks and saves | 0 |

The payment company takes 0.01 to 0.1 seconds to answer. That is why asking is not enough: a slow old answer can be saved after a fast new one. The numbers come from a small simulation.

## Emails that go out twice

After the work, the worker sends a receipt through an email service and then marks the event as done. The email service is not part of our database, so the two cannot be saved together.

**The test:** the same 2,000 payments and 5 power cuts as before. The email service takes 0.05 seconds to answer. At the end, we count the payments with more than one receipt.

| The worker | Payments with two receipts |
|---|---|
| Sends the email | about 25 |
| Sends the event ID with it, and the email service ignores IDs it has seen | 0 |

About 100 x 0.05 = 5 emails are on their way at any moment, and there are 5 crashes. In both cases every payment should be credited once and get at least one receipt.

Sending the email after marking the event as done would not help. A crash in between would then mean no receipt at all.

## The rules

Each claim holds only if it is true in every run.

| # | Claim | Holds if |
|---|---|---|
| 6 | The content of an event cannot be trusted to be current | Saving what the event says leaves at least one customer wrong, and locking, asking and saving leaves none |
| 7 | Asking without a lock is not enough | At least one customer is wrong |
| 8 | The inbox alone cannot stop double emails, but an ID can | Without the ID at least one payment has two receipts. With it, none has. Every payment is credited once and has a receipt |
