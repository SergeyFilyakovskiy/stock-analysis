import asyncio
import json
import logging
from collections.abc import Awaitable, Callable

import aio_pika

from app.core.config import settings
from app.infrastructure.messaging.schemas import ForecastCompletedEvent


logger = logging.getLogger(__name__)

_EXCHANGE_NAME = "forecast.events"
_QUEUE_NAME = "notification-service.forecast.completed"
_ROUTING_KEYS = ("forecast.completed", "forecast.failed")
_RECONNECT_DELAY_SECONDS = 5


async def consume_forecast_events(
    on_forecast_completed: Callable[[ForecastCompletedEvent], Awaitable[None]],
) -> None:
    seen_ids: set[str] = set()
    while True:
        connection = None
        try:
            connection = await aio_pika.connect(settings.rabbitmq_url)
            channel = await connection.channel()
            await channel.set_qos(prefetch_count=10)
            exchange = await channel.declare_exchange(
                _EXCHANGE_NAME,
                aio_pika.ExchangeType.TOPIC,
                durable=True,
            )
            queue = await channel.declare_queue(_QUEUE_NAME, durable=True)
            for routing_key in _ROUTING_KEYS:
                await queue.bind(exchange, routing_key=routing_key)
            async with queue.iterator() as queue_iterator:
                async for message in queue_iterator:
                    async with message.process():
                        try:
                            message_id = message.message_id or ""
                            if message_id and message_id in seen_ids:
                                continue
                            event = ForecastCompletedEvent.from_dict(json.loads(message.body))
                            await on_forecast_completed(event)
                            if message_id:
                                seen_ids.add(message_id)
                                if len(seen_ids) > 10_000:
                                    seen_ids.clear()
                        except Exception:
                            logger.exception("Error processing forecast event")
        except asyncio.CancelledError:
            raise
        except Exception:
            logger.exception("Forecast consumer disconnected")
        finally:
            if connection is not None:
                await connection.close()
        await asyncio.sleep(_RECONNECT_DELAY_SECONDS)
