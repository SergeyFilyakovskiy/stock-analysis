import asyncio
import json
import logging
from collections.abc import Callable, Awaitable

import aio_pika

from app.core.config import settings
from app.infrastructure.messaging.schemas import AlertTriggeredEvent

logger = logging.getLogger(__name__)

_EXCHANGE_NAME = "portfolio.events"
_QUEUE_NAME    = "notification-service.alert.triggered"
_ROUTING_KEY   = "alert.triggered"
_RECONNECT_DELAY_SECONDS = 5


async def consume_alert_events(
    on_alert_triggered: Callable[[AlertTriggeredEvent], Awaitable[None]],
) -> None:
    seen_ids: set[str] = set()

    while True:
        connection = None
        try:
            connection = await aio_pika.connect(settings.rabbitmq_url)
            channel    = await connection.channel()
            await channel.set_qos(prefetch_count=10)

            exchange = await channel.declare_exchange(
                _EXCHANGE_NAME, aio_pika.ExchangeType.TOPIC, durable=True
            )
            queue = await channel.declare_queue(_QUEUE_NAME, durable=True)
            await queue.bind(exchange, routing_key=_ROUTING_KEY)

            logger.info("Listening on queue: %s", _QUEUE_NAME)

            async with queue.iterator() as q_iter:
                async for message in q_iter:
                    async with message.process():
                        try:
                            msg_id = message.message_id or ""
                            if msg_id and msg_id in seen_ids:
                                continue

                            event = AlertTriggeredEvent.from_dict(json.loads(message.body))
                            await on_alert_triggered(event)

                            if msg_id:
                                seen_ids.add(msg_id)
                                if len(seen_ids) > 10_000:
                                    seen_ids.clear()
                        except Exception:
                            logger.exception("Error processing alert.triggered")
        except asyncio.CancelledError:
            raise
        except Exception:
            logger.exception("Alert consumer disconnected")
        else:
            logger.warning("Alert consumer stopped")
        finally:
            if connection is not None:
                await connection.close()

        await asyncio.sleep(_RECONNECT_DELAY_SECONDS)