# Plandalf for Python

The Python client for the [Plandalf API](https://plandalf.com/docs). It needs
Python 3.9 or later.

```sh
python -m pip install plandalf
```

Keep credentials on your server. The examples read an API key from
`PLANDALF_API_KEY`. Both clients send a bearer header to
`https://admin.plandalf.dev/api` by default. Use a context manager to close
the HTTP connection pool. HTTP failures raise `httpx.HTTPStatusError`.
Request bodies accept a dictionary or a Pydantic model from `plandalf.models`.
The API enforces business rules and field limits.

## Check your organization

```python
import os
from plandalf import Client

with Client(os.environ["PLANDALF_API_KEY"]) as client:
    organization = client.organization_show()
    print(organization.name, organization.default_currency)
```

## Search prices asynchronously

```python
import asyncio
import os
from plandalf import AsyncClient


async def main():
    async with AsyncClient(os.environ["PLANDALF_API_KEY"]) as client:
        prices = await client.prices_index(search="course")
        for price in prices.data:
            print(price.id, price.currency, price.amount_cents)


asyncio.run(main())
```

## List checkouts

Each page has a `next_cursor` until you reach the last one.

```python
import os
from plandalf import Client

with Client(os.environ["PLANDALF_API_KEY"]) as client:
    cursor = None
    while True:
        page = client.checkouts_index(per_page=50, cursor=cursor)
        for checkout in page.data:
            print(checkout.id, checkout.status)
        cursor = page.next_cursor
        if not cursor:
            break
```

## Verify an incoming webhook

Pass the original request bytes and the Plandalf-Signature header before
parsing JSON. The verifier checks the HMAC-SHA256 signature and rejects
timestamps more than 300 seconds from the server clock in either direction.

```python
import json
import os
from plandalf import verify_webhook


def read_event(raw_body: bytes, headers):
    signature = headers.get("Plandalf-Signature", "")
    secret = os.environ["PLANDALF_WEBHOOK_SECRET"]
    if not verify_webhook(raw_body, signature, secret):
        raise ValueError("Invalid webhook")
    return json.loads(raw_body)
```

## Development

Install with `python -m pip install -e '.[dev]'`. Run
`python generate.py openapi.json` with the Plandalf API description to refresh
both clients, models and synthetic HTTP cases. Method names follow the
operation ID with the v1 prefix removed and separators converted to
underscores. The siteOAuth group uses site_connection. Review the generated
diff, then run `python -m pytest`.
