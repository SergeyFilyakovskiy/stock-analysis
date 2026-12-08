import json
from datetime import datetime, timezone
from uuid import uuid4

import aio_pika

from app.core.config import settings


class ForecastEventPublisher:
    async def publish(self, routing_key: str, event: dict) -> None:
        connection = await aio_pika.connect_robust(settings.rabbitmq_url)
        try:
            channel = await connection.channel()
            exchange = await channel.declare_exchange(
                "forecast.events",
                aio_pika.ExchangeType.TOPIC,
                durable=True,
            )
            payload = {
                "event_id": str(uuid4()),
                "generated_at": datetime.now(timezone.utc).isoformat(),
                **event,
            }
            await exchange.publish(
                aio_pika.Message(
                    json.dumps(payload).encode(),
                    message_id=payload["event_id"],
                    delivery_mode=aio_pika.DeliveryMode.PERSISTENT,
                    content_type="application/json",
                ),
                routing_key=routing_key,
            )
        finally:
            await connection.close()
