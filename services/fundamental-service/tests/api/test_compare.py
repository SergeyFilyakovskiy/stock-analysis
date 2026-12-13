# tests/api/test_compare.py
import pytest


@pytest.mark.asyncio
async def test_compare_returns_200(client):
    response = await client.post(
        "/api/v1/fundamental/compare",
        json={"tickers": ["AAPL", "MSFT"]},  # ← минимум 2
    )
    assert response.status_code == 200, response.json()


@pytest.mark.asyncio
async def test_compare_unknown_ticker_excluded(client):
    """Неизвестные тикеры не вызывают 500 — просто отсутствуют в ответе."""
    response = await client.post(
        "/api/v1/fundamental/compare",
        json={"tickers": ["AAPL", "UNKNOWN"]},  # ← 2 тикера, один неизвестный
    )
    assert response.status_code in (200, 404), response.json()
    if response.status_code == 200:
        tickers_in_response = [c["ticker"] for c in response.json()]
        assert "UNKNOWN" not in tickers_in_response


@pytest.mark.asyncio
async def test_compare_single_ticker_returns_422(client):
    """Меньше 2 тикеров — валидационная ошибка."""
    response = await client.post(
        "/api/v1/fundamental/compare",
        json={"tickers": ["AAPL"]},
    )
    assert response.status_code == 422


@pytest.mark.asyncio
async def test_compare_no_tickers_returns_422(client):
    response = await client.post(
        "/api/v1/fundamental/compare",
        json={},
    )
    assert response.status_code == 422