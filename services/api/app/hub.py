import asyncio
import json
from typing import Any, Callable, Optional

from fastapi import WebSocket


class Client:
    __slots__ = ("ws", "role", "pid", "send_lock")

    def __init__(self, ws: WebSocket, role: str, pid: Optional[int]):
        self.ws = ws
        self.role = role
        self.pid = pid
        self.send_lock = asyncio.Lock()


class Hub:
    def __init__(self) -> None:
        self.clients: dict[WebSocket, Client] = {}

    async def connect(self, ws: WebSocket, role: str, pid: Optional[int] = None) -> Client:
        await ws.accept()
        client = Client(ws, role, pid)
        self.clients[ws] = client
        return client

    def disconnect(self, ws: WebSocket) -> None:
        self.clients.pop(ws, None)

    async def send(self, ws: WebSocket, payload: dict) -> None:
        client = self.clients.get(ws)
        if not client:
            return
        text = json.dumps(payload, ensure_ascii=False, separators=(",", ":"))
        try:
            async with client.send_lock:
                await ws.send_text(text)
        except Exception:
            self.disconnect(ws)

    async def broadcast(self, payload: dict, role: Optional[str] = None) -> None:
        text = json.dumps(payload, ensure_ascii=False, separators=(",", ":"))
        dead = []
        for ws, client in list(self.clients.items()):
            if role and client.role != role:
                continue
            try:
                async with client.send_lock:
                    await ws.send_text(text)
            except Exception:
                dead.append(ws)
        for ws in dead:
            self.disconnect(ws)

    async def broadcast_personal(self, factory: Callable[[int], Optional[dict]]) -> None:
        for ws, client in list(self.clients.items()):
            if client.role != "h5" or client.pid is None:
                continue
            payload = factory(client.pid)
            if payload is not None:
                await self.send(ws, payload)

    async def send_to_pid(self, pid: int, payload: dict) -> None:
        """只发给某个已签到参与者本人的手机端连接（同一个人多开则都发）。"""
        for ws, client in list(self.clients.items()):
            if client.role == "h5" and client.pid == pid:
                await self.send(ws, payload)

    def online_h5(self) -> int:
        return sum(1 for c in self.clients.values() if c.role == "h5")

    def screen_count(self) -> int:
        return sum(1 for c in self.clients.values() if c.role == "screen")
