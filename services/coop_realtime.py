"""Coop Realtime Manager supporting local memory and Redis Pub/Sub scaling."""
import os
import json
import asyncio
import logging
from typing import Dict, Optional
from fastapi import WebSocket

logger = logging.getLogger("uvicorn.error")

class CoopWebSocketManager:
    """Hybrid Realtime Manager:
    - M?c ??nh: Local in-memory lock-protected broadcaster cho single instance.
    - Scale ?a worker / ?a server: T? ??ng k?ch ho?t Redis Pub/Sub khi c? c?u h?nh REDIS_URL.
    """

    def __init__(self):
        self.rooms: Dict[int, Dict[WebSocket, asyncio.Lock]] = {}
        self.redis_url = os.getenv("REDIS_URL", "").strip()
        self._redis_client = None
        self._pubsub_task = None

    async def init_redis(self):
        if not self.redis_url:
            return
        try:
            import redis.asyncio as aioredis
            self._redis_client = aioredis.from_url(self.redis_url, decode_responses=True)
            self._pubsub_task = asyncio.create_task(self._redis_listener())
            logger.info("CoopWebSocketManager: ?? k?t n?i Redis Pub/Sub th?nh c?ng ?? scale ?a worker.")
        except ImportError:
            logger.warning("CoopWebSocketManager: REDIS_URL ?? c?u h?nh nh?ng g?i 'redis' ch?a c?i ??t. Ch?y ch? ?? In-Memory.")
        except Exception as e:
            logger.error(f"CoopWebSocketManager: Kh?ng th? k?t n?i Redis ({e}). Ch?y ch? ?? In-Memory fallback.")

    async def _redis_listener(self):
        try:
            pubsub = self._redis_client.pubsub()
            await pubsub.psubscribe("coop:room:*")
            async for message in pubsub.listen():
                if message["type"] == "pmessage":
                    channel = message["channel"]
                    room_id = int(channel.split(":")[-1])
                    payload = json.loads(message["data"])
                    await self._local_broadcast(room_id, payload)
        except asyncio.CancelledError:
            pass
        except Exception as e:
            logger.error(f"L?i lu?ng Redis listener: {e}")

    async def connect(self, room_id: int, websocket: WebSocket) -> None:
        self.rooms.setdefault(room_id, {})[websocket] = asyncio.Lock()

    def disconnect(self, room_id: int, websocket: WebSocket) -> None:
        room_connections = self.rooms.get(room_id)
        if room_connections is not None:
            room_connections.pop(websocket, None)
            if not room_connections:
                self.rooms.pop(room_id, None)

    async def send_one(self, websocket: WebSocket, lock: asyncio.Lock, payload: dict) -> bool:
        try:
            async with lock:
                await websocket.send_json(payload)
            return True
        except Exception:
            return False

    async def send_personal(self, room_id: int, websocket: WebSocket, payload: dict) -> bool:
        lock = self.rooms.get(room_id, {}).get(websocket)
        if lock is None:
            return False
        return await self.send_one(websocket, lock, payload)

    async def _local_broadcast(self, room_id: int, payload: dict) -> None:
        room_connections = list(self.rooms.get(room_id, {}).items())
        if not room_connections:
            return
        results = await asyncio.gather(*(
            self.send_one(websocket, lock, payload)
            for websocket, lock in room_connections
        ), return_exceptions=True)
        for (websocket, _), result in zip(room_connections, results):
            if result is not True:
                self.disconnect(room_id, websocket)

    async def broadcast(self, room_id: int, payload: dict) -> None:
        if self._redis_client:
            try:
                channel = f"coop:room:{room_id}"
                await self._redis_client.publish(channel, json.dumps(payload))
                return
            except Exception as e:
                logger.warning(f"L?i publish Redis ({e}), fallback sang broadcast n?i b?")
        await self._local_broadcast(room_id, payload)

coop_ws_manager = CoopWebSocketManager()
