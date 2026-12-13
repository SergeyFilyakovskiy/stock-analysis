from decimal import Decimal

import pytest


@pytest.mark.asyncio
async def test_get_market_indices_includes_prices(client, populated_repo, fake_primary):
    fake_primary.prices["I:SPX"] = Decimal("6012.34")

    response = await client.get("/api/v1/market/indices")

    assert response.status_code == 200
    assert response.json() == [{
        "index_code": "SPX",
        "name": "S&P 500",
        "description": None,
        "is_active": True,
        "price": "6012.34",
    }]


@pytest.mark.asyncio
async def test_get_market_indices_keeps_metadata_when_price_is_unavailable(
    client, populated_repo, fake_primary, fake_fallback
):
    fake_primary.should_fail = True
    fake_fallback.should_fail = True

    response = await client.get("/api/v1/market/indices")

    assert response.status_code == 200
    assert response.json()[0]["index_code"] == "SPX"
    assert response.json()[0]["price"] is None
