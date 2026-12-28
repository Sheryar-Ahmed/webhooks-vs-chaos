# Your customer paid. Your app never heard about it.

**Work in progress.** When a customer pays, the payment company sends your server a message, called a webhook. If your server crashes at the wrong moment, that event can be lost, or handled twice.

This project builds the common ways to receive webhooks, crashes each one on purpose, and counts what it loses.

The [predictions](docs/method.md) are published before the first run.
