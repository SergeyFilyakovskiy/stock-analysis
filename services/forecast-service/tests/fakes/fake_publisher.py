class FakePublisher:
    """Запоминает опубликованные события вместо RabbitMQ."""

    def __init__(self) -> None:
        self.events: list[tuple[str, dict]] = []

    async def publish(self, routing_key: str, event: dict) -> None:
        self.events.append((routing_key, event))
