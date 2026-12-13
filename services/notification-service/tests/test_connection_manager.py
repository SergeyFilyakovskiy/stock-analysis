import pytest
from unittest.mock import AsyncMock, MagicMock

from fastapi import WebSocket

from app.websocket.connection_manager import ConnectionManager


@pytest.fixture
def manager() -> ConnectionManager:
    return ConnectionManager()


def make_ws() -> MagicMock:
    ws = MagicMock(spec=WebSocket)
    ws.accept = AsyncMock()
    ws.send_json = AsyncMock()
    ws.close = AsyncMock()
    return ws


@pytest.mark.asyncio
async def test_connect_registers_socket(manager):
    ws = make_ws()
    await manager.connect("user_1", ws)
    assert manager.active_users == 1
    ws.accept.assert_awaited_once()


@pytest.mark.asyncio
async def test_disconnect_removes_socket(manager):
    ws = make_ws()
    await manager.connect("user_1", ws)
    await manager.disconnect("user_1", ws)
    assert manager.active_users == 0


@pytest.mark.asyncio
async def test_send_delivers_payload(manager):
    ws = make_ws()
    await manager.connect("user_1", ws)
    payload = {"type": "price_alert", "data": {"ticker": "AAPL"}}
    await manager.send("user_1", payload)
    ws.send_json.assert_awaited_once_with(payload)


@pytest.mark.asyncio
async def test_send_to_unknown_user_does_nothing(manager):
    # No exception should be raised
    await manager.send("ghost_user", {"type": "price_alert", "data": {}})


@pytest.mark.asyncio
async def test_multiple_sockets_same_user(manager):
    ws1, ws2 = make_ws(), make_ws()
    await manager.connect("user_1", ws1)
    await manager.connect("user_1", ws2)
    assert manager.active_users == 1  # один user, два сокета

    await manager.send("user_1", {"type": "ping"})
    ws1.send_json.assert_awaited_once()
    ws2.send_json.assert_awaited_once()


@pytest.mark.asyncio
async def test_dead_socket_removed_on_send(manager):
    ws = make_ws()
    ws.send_json = AsyncMock(side_effect=RuntimeError("connection closed"))
    await manager.connect("user_1", ws)
    # Не должно кидать исключение, просто убирает мёртвый сокет
    await manager.send("user_1", {"type": "price_alert", "data": {}})
    assert manager.active_users == 0


@pytest.mark.asyncio
async def test_disconnect_all_closes_sockets(manager):
    ws1, ws2 = make_ws(), make_ws()
    await manager.connect("user_1", ws1)
    await manager.connect("user_2", ws2)
    await manager.disconnect_all()
    assert manager.active_users == 0
    ws1.close.assert_awaited_once()
    ws2.close.assert_awaited_once()