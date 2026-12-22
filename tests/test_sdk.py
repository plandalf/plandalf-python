import asyncio
import hmac
import json
import re
from pathlib import Path
from unittest.mock import patch

import httpx
import pytest
import respx
from pydantic import ValidationError

from plandalf import AsyncClient, Client, models, verify_webhook

cases = json.loads(Path(__file__).with_name("cases.json").read_text())
base = "https://admin.plandalf.dev/api"


@pytest.mark.parametrize("name", cases)
@pytest.mark.parametrize("asynchronous", [False, True])
@respx.mock
def test_operations(name, asynchronous):
    verb, path, status, kwargs, data = cases[name]
    path = re.sub(
        r"{(\w+)}",
        lambda match: str(
            kwargs[re.sub("[A-Z]", lambda m: "_" + m[0].lower(), match[1])]
        ),
        path,
    )
    route = respx.request(verb, base + path).respond(status, json=data)

    async def run():
        async with AsyncClient("fixture") as client:
            return await getattr(client, name)(**kwargs)

    if asynchronous:
        result = asyncio.run(run())
    else:
        with Client("fixture") as client:
            result = getattr(client, name)(**kwargs)
    assert result.model_dump(exclude_unset=True) == data
    assert route.call_count == 1
    request = route.calls.last.request
    assert request.headers["authorization"] == "Bearer fixture"
    assert not request.url.query
    assert (json.loads(request.content) if request.content else None) == kwargs.get(
        "body"
    )


@respx.mock
def test_filters_errors_and_path():
    route = respx.get(base + "/v1/prices").respond(json={"data": []})
    with Client("fixture") as client:
        client.prices_index(search="two words", ids=[12, 34])
        assert route.calls.last.request.url.params.multi_items() == [
            ("search", "two words"),
            ("ids[]", "12"),
            ("ids[]", "34"),
        ]
        respx.delete(base + "/v1/discounts/a%20b%3Fc").respond(401)
        with pytest.raises(httpx.HTTPStatusError):
            client.discounts_destroy("a b?c")
        with pytest.raises(ValueError):
            client.discounts_destroy("..")
        with pytest.raises(ValidationError):
            client.checkouts_store({})


@respx.mock
def test_response_shapes():
    with Client("fixture") as client:
        checkout = respx.post(base + "/v1/checkouts").respond(
            201, json={"session": {"id": "example"}, "token": "fixture"}
        )
        assert client.checkouts_store(
            models.CheckoutsStoreRequest(offer="example")
        ).session == {"id": "example"}
        assert json.loads(checkout.calls.last.request.content) == {"offer": "example"}
        data = cases["subscriptions_show"][-1].copy()
        data.pop("recovery")
        data.update(items=[], ended_at=None, livemode=False, current_period_end=123)
        route = respx.get(base + "/v1/subscriptions/example").respond(json=data)
        assert (
            client.subscriptions_show("example", include_recovery=False).recovery
            is None
        )
        assert route.calls.last.request.url.params["include_recovery"] == "0"
        respx.post(base + "/v1/affiliate/refunds").respond(
            202, json={"status": "pending"}
        )
        assert (
            client.affiliate_refunds_store(**cases["affiliate_refunds_store"][3]).status
            == "pending"
        )
        respx.get(base + "/v1/customers/1").respond(
            json={"data": cases["customers_show"][-1]}
        )
        assert isinstance(client.customers_show(1), models.CustomerApiResponse)


@pytest.mark.parametrize("offset", [-301, -300, 0, 300, 301])
@patch("plandalf.webhooks.time.time", return_value=1700000000)
def test_webhook(clock, offset):
    body = b'{"a": 1}\n'
    t = 1700000000 + offset
    digest = hmac.new(b"fixture", str(t).encode() + b"." + body, "sha256").hexdigest()
    header = f"t={t},v1={digest}"
    assert verify_webhook(body, header, "fixture") == (abs(offset) <= 300)
    assert not verify_webhook(body.strip(), header, "fixture")
    assert not verify_webhook(body, header, "wrong")
    assert not verify_webhook(body, "", "fixture")
    assert not verify_webhook(body, header + ",t=0", "fixture")


@respx.mock
def test_checkouts_can_be_paged():
    page = cases["checkouts_index"][4]
    route = respx.get(base + "/v1/checkouts").respond(json=page)
    with Client("fixture") as client:
        client.checkouts_index(per_page=50, cursor="next page")
    assert route.calls.last.request.url.params.multi_items() == [
        ("per_page", "50"),
        ("cursor", "next page"),
    ]
