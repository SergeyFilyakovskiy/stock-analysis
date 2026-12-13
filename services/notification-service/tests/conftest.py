import pytest
from unittest.mock import AsyncMock, MagicMock

from fastapi import WebSocket


@pytest.fixture
def mock_websocket() -> MagicMock:
    ws = MagicMock(spec=WebSocket)
    ws.accept = AsyncMock()
    ws.send_json = AsyncMock()
    ws.close = AsyncMock()
    return ws