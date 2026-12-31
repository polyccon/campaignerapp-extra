# campaignerapi

In order to run everything in docker remember to run the migrations first in the backend web container
This will be later automated as part of docker-compose

## Setup

Copy `.env.example` to `.env` and fill in your email details, then run
`make build`, `make migrate` and `make up`.

## Sending emails

Each message has a `recipient`, a `sending_datetime` for the first email and
`max_sends` (default 5, including the first). After each send, the next one is
scheduled at a random time. Sending stops at `max_sends`, or when `is_active` is
unticked in the admin. Every attempt is recorded in the send log.

Docker Compose connects to its own RabbitMQ. Outside Docker the broker defaults
to `amqp://localhost`; set `CELERY_BROKER_URL` to override either.

Optional environment variables (seconds):

| Variable | Default |
| --- | --- |
| `FOLLOW_UP_MIN_DELAY_SECONDS` | 86400 (1 day) |
| `FOLLOW_UP_MAX_DELAY_SECONDS` | 259200 (3 days) |
| `SEND_RETRY_DELAY_SECONDS` | 300 |

For quick testing, set the follow-up delays to something like 60 and 120.

Run the tests with `make manage MANAGE_CMD=test`.
