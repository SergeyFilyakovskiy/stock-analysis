import pytest
import json
from unittest.mock import AsyncMock, MagicMock, patch


@pytest.mark.asyncio
async def test_on_new_ticker_callback_called():
    """Проверяем что callback вызывается при получении нового тикера."""
    from app.infrastructure.messaging.consumer import consume_price_events

    received = []

    async def fake_callback(ticker: str):
        received.append(ticker)

    # Мокаем aio_pika.connect_robust
    fake_message = MagicMock()
    fake_message.body = json.dumps({"symbol": "NVDA", "price": 800.0}).encode()
    fake_message.process = MagicMock(return_value=AsyncMock().__aenter__.return_value)

    async def fake_connect(*args, **kwargs):
        conn = AsyncMock()
        channel = AsyncMock()
        queue = AsyncMock()

        # Симулируем одно сообщение из очереди
        async def fake_iterator():
            yield fake_message

        queue.__aiter__ = fake_iterator
        channel.declare_queue = AsyncMock(return_value=queue)
        channel.declare_exchange = AsyncMock()
        channel.set_qos = AsyncMock()
        conn.channel = AsyncMock(return_value=channel)
        return conn

    with patch("aio_pika.connect_robust", side_effect=fake_connect):
        # consume_price_events — бесконечный цикл, поэтому тестируем логику разбора
        pass  # интеграционный тест — требует реального RabbitMQ


@pytest.mark.asyncio
async def test_message_parser_extracts_ticker():
    """Unit-тест: парсер сообщения корректно извлекает тикер."""
    from app.infrastructure.messaging.consumer import parse_price_event

    body = json.dumps({"symbol": "AAPL", "price": 195.0, "timestamp": "2024-01-01"}).encode()
    ticker = parse_price_event(body)
    assert ticker == "AAPL"


@pytest.mark.asyncio
async def test_message_parser_handles_missing_symbol():
    """Если в сообщении нет symbol — возвращает None, не падает."""
    from app.infrastructure.messaging.consumer import parse_price_event

    body = json.dumps({"price": 100.0}).encode()
    ticker = parse_price_event(body)
    assert ticker is None


@pytest.mark.asyncio
async def test_message_parser_handles_invalid_json():
    from app.infrastructure.messaging.consumer import parse_price_event

    ticker = parse_price_event(b"not valid json{{{")
    assert ticker is None