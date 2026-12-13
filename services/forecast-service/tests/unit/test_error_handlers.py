import json

from app.domain.exceptions import (
    AccessDeniedError,
    ForecastNotFoundError,
    InsufficientHistoryError,
    InvalidOHLCVError,
    MarketServiceError,
)
from app.main import access_denied, invalid_data, market_unavailable, not_found, insufficient_history


def _body(response) -> dict:
    return json.loads(response.body)


async def test_insufficient_history_maps_to_422_with_code():
    response = await insufficient_history(None, InsufficientHistoryError(100, 250))
    assert response.status_code == 422
    assert _body(response)["code"] == "INSUFFICIENT_HISTORY"


async def test_not_found_maps_to_404():
    response = await not_found(None, ForecastNotFoundError("missing"))
    assert response.status_code == 404


async def test_access_denied_maps_to_403():
    response = await access_denied(None, AccessDeniedError("denied"))
    assert response.status_code == 403


async def test_market_unavailable_maps_to_503():
    response = await market_unavailable(None, MarketServiceError("GetOHLCV", "UNAVAILABLE"))
    assert response.status_code == 503


async def test_invalid_data_maps_to_422():
    response = await invalid_data(None, InvalidOHLCVError("bad bar"))
    assert response.status_code == 422
