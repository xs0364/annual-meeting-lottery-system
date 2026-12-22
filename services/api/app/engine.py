import asyncio
import math
import os
import random
import time
from typing import Optional

from .config import AVATARS, BOT_NAMES
from .hub import Hub

DISTANCE = float(os.getenv("RACE_DISTANCE", "125"))       # meters
MAX_DURATION = float(os.getenv("RACE_MAX_DURATION", "150"))  # seconds
TICK = 0.05               # 20 Hz simulation
BROADCAST_EVERY = 0.25    # 4 Hz race updates
COUNTDOWN_SECONDS = 5.0

V_MIN = 0.6
V_MAX = 3.6
TPS_REF = 8.0
TAP_CAP = 12


def race_name(h: dict) -> str:
    """大屏竞速以英文短名为主显示。"""
    short = (h.get("lottery_name") or "").strip()
    if short:
        return short
    en = (h.get("english_name") or "").strip()
    if en:
        return en.split()[0].upper()
    return h.get("nickname") or ""


class Player:
    def __init__(self, pid: str, name: str, avatar: str, lane: int, bot: bool = False, rate: float = 0.0):
        self.pid = str(pid)
        self.name = name
        self.avatar = avatar
        self.lane = lane
        self.bot = bot
        self.rate = rate
        self.phase = random.random() * math.tau
        self.progress = 0.0
        self.speed = 0.0
        self.finish_ms: Optional[float] = None
        self.rank: Optional[int] = None
        self.last_seq = 0
        self.taps: list[float] = []

    def tap(self, n: int, now: float) -> None:
        n = max(0, min(4, int(n)))
        if n == 0:
            return
        self.taps.extend([now] * n)
        # keep only the last second, and never more than the hard cap
        self.taps = [t for t in self.taps if now - t <= 1.0][-TAP_CAP:]

    def tps(self, now: float) -> float:
        self.taps = [t for t in self.taps if now - t <= 1.0]
        return float(len(self.taps))


class RaceEngine:
    def __init__(self, hub: Hub) -> None:
        self.hub = hub
        self.state = "idle"
        self.mode = "click"
        self.players: dict[str, Player] = {}
        self.session_id = 0
        self.distance = DISTANCE
        self.started = 0.0
        self.countdown_end = 0.0
        self.final_elapsed_ms = 0
        self._last_tick = 0.0
        self._last_broadcast = 0.0
        self._settle_task: Optional[asyncio.Task] = None

    # ---------- lifecycle ----------

    async def run(self) -> None:
        while True:
            await asyncio.sleep(TICK)
            await self._tick()

    async def _tick(self) -> None:
        now = time.monotonic()

        if self.state == "countdown":
            if now >= self.countdown_end:
                self.state = "running"
                self.started = now
                self._last_tick = now
                self._last_broadcast = now
                await self.hub.broadcast({"type": "race.state", "data": self.state_payload()})
            return

        if self.state != "running":
            return

        dt = min(0.2, now - self._last_tick) if self._last_tick else TICK
        self._last_tick = now
        elapsed = now - self.started

        for p in self.players.values():
            if p.finish_ms is not None:
                continue
            if p.bot:
                tps = max(0.0, p.rate + 0.9 * math.sin(now * 0.8 + p.phase))
            else:
                tps = p.tps(now)
            p.speed = V_MIN + (V_MAX - V_MIN) * min(1.0, tps / TPS_REF)
            p.progress = min(self.distance, p.progress + p.speed * dt)
            if p.progress >= self.distance:
                p.finish_ms = (now - self.started) * 1000.0

        if elapsed >= MAX_DURATION or all(p.finish_ms is not None for p in self.players.values()):
            await self._finish(now)
            return

        if now - self._last_broadcast >= BROADCAST_EVERY:
            self._last_broadcast = now
            await self.hub.broadcast({"type": "race.tick", "data": self.snapshot()}, role="screen")
            await self.hub.broadcast_personal(lambda pid: self.me_payload(pid))

    async def _finish(self, now: float) -> None:
        self.final_elapsed_ms = int((now - self.started) * 1000)
        self.state = "settling"
        self.ordered()
        await self.hub.broadcast({"type": "race.state", "data": self.state_payload()})
        if self._settle_task:
            self._settle_task.cancel()
        self._settle_task = asyncio.create_task(self._settle())

    async def _settle(self) -> None:
        await asyncio.sleep(2.0)  # let the finish animation breathe
        if self.state != "settling":
            return
        self.state = "result"
        top = self.ordered()[:10]
        await self.hub.broadcast({
            "type": "race.finish",
            "data": {
                "state": "result",
                "mode": self.mode,
                "elapsedMs": self.final_elapsed_ms,
                "total": len(self.players),
                "top": [self.player_public(p) for p in top],
            },
        })
        await self.hub.broadcast({"type": "race.state", "data": self.state_payload()})
        await self.hub.broadcast_personal(lambda pid: self.me_payload(pid))

    # ---------- control ----------

    async def start(self, humans: list[dict], bot_target: int = 12) -> tuple[bool, str]:
        if self.state in ("ready", "countdown", "running"):
            return False, "race_in_progress"
        self.mode = "click"
        if not humans and bot_target <= 0:
            return False, "no_players"

        self.session_id += 1
        self.players = {}
        lane = 0

        for h in humans:
            lane += 1
            self.players[str(h["id"])] = Player(
                pid=str(h["id"]),
                name=race_name(h),
                avatar=h["avatar_key"],
                lane=lane,
            )

        bots = max(0, bot_target - len(humans))
        for i in range(bots):
            lane += 1
            name = BOT_NAMES[i % len(BOT_NAMES)]
            if i >= len(BOT_NAMES):
                name = f"{name}{i // len(BOT_NAMES) + 1}"
            self.players[f"bot-{self.session_id}-{i}"] = Player(
                pid=f"bot-{self.session_id}-{i}",
                name=name,
                avatar=AVATARS[i % len(AVATARS)]["key"],
                lane=lane,
                bot=True,
                rate=random.uniform(4.2, 7.6),
            )

        # 第一步只进入「选手入场」阶段：手机端先跳到比赛页面，等主持人确认大家都进来后
        # 再由 go() 启动 5 秒倒计时
        self.state = "ready"
        self.started = 0.0
        self.countdown_end = 0.0
        self.final_elapsed_ms = 0
        self._last_tick = 0.0
        self._last_broadcast = 0.0

        await self.hub.broadcast({"type": "race.state", "data": self.state_payload()})
        await self.hub.broadcast({"type": "race.tick", "data": self.snapshot()}, role="screen")
        await self.hub.broadcast_personal(lambda pid: self.me_payload(pid))
        return True, ""

    async def go(self) -> tuple[bool, str]:
        """主持人确认选手都进入比赛页面后点「开始倒计时」：ready → countdown（5 秒）→ running。"""
        if self.state != "ready":
            return False, "not_ready"
        self.state = "countdown"
        self.started = 0.0
        self.countdown_end = time.monotonic() + COUNTDOWN_SECONDS
        self.final_elapsed_ms = 0
        self._last_tick = 0.0
        self._last_broadcast = 0.0
        await self.hub.broadcast({"type": "race.state", "data": self.state_payload()})
        await self.hub.broadcast_personal(lambda pid: self.me_payload(pid))
        return True, ""

    async def reset(self) -> None:
        if self._settle_task:
            self._settle_task.cancel()
            self._settle_task = None
        self.state = "idle"
        self.players = {}
        self.started = 0.0
        self.countdown_end = 0.0
        self.final_elapsed_ms = 0
        await self.hub.broadcast({"type": "race.state", "data": self.state_payload()})
        await self.hub.broadcast_personal(lambda pid: self.me_payload(pid))

    def tap(self, pid: Optional[int], data: dict) -> None:
        if pid is None or self.state != "running":
            return
        player = self.players.get(str(pid))
        if not player or player.finish_ms is not None:
            return
        try:
            seq = int(data.get("seq", 0))
            n = int(data.get("n", 0))
        except (TypeError, ValueError):
            return
        if seq <= player.last_seq:
            return
        player.last_seq = seq
        player.tap(n, time.monotonic())

    # ---------- views ----------

    def ordered(self) -> list[Player]:
        finished = [p for p in self.players.values() if p.finish_ms is not None]
        unfinished = [p for p in self.players.values() if p.finish_ms is None]
        finished.sort(key=lambda p: p.finish_ms or 0)
        unfinished.sort(key=lambda p: p.progress, reverse=True)
        result = finished + unfinished
        for i, p in enumerate(result, 1):
            p.rank = i
        return result

    def state_payload(self) -> dict:
        now = time.monotonic()
        countdown_ms = 0
        if self.state == "countdown":
            countdown_ms = max(0, int((self.countdown_end - now) * 1000))
        if self.state == "result":
            elapsed_ms = self.final_elapsed_ms
        elif self.started:
            elapsed_ms = int((now - self.started) * 1000)
        else:
            elapsed_ms = 0
        return {
            "state": self.state,
            "mode": self.mode,
            "sessionId": self.session_id,
            "countdownMs": countdown_ms,
            "elapsedMs": elapsed_ms,
            "total": len(self.players),
            "distance": self.distance,
        }

    def snapshot(self) -> dict:
        ordered = self.ordered()
        players = sorted(ordered, key=lambda p: p.lane)
        now = time.monotonic()
        if self.state == "result":
            elapsed_ms = self.final_elapsed_ms
        elif self.started:
            elapsed_ms = int((now - self.started) * 1000)
        else:
            elapsed_ms = 0
        return {
            "state": self.state,
            "mode": self.mode,
            "sessionId": self.session_id,
            "elapsedMs": elapsed_ms,
            "distance": self.distance,
            "total": len(players),
            "players": [self.player_public(p) for p in players],
        }

    def player_public(self, p: Player) -> dict:
        return {
            "pid": p.pid,
            "name": p.name,
            "avatar": p.avatar,
            "lane": p.lane,
            "bot": p.bot,
            "rank": p.rank or 0,
            "p": int(round(p.progress / self.distance * 1000)),
            "speed": round(p.speed, 2),
            "fin": p.finish_ms is not None,
            "ms": int(p.finish_ms) if p.finish_ms is not None else None,
        }

    def me_payload(self, pid: int) -> dict:
        p = self.players.get(str(pid))
        if not p:
            return {
                "type": "race.me",
                "data": {
                    "inRace": False,
                    "state": self.state,
                    "mode": self.mode,
                    "total": len(self.players),
                },
            }
        return {
            "type": "race.me",
            "data": {
                "inRace": True,
                "state": self.state,
                "mode": self.mode,
                "rank": p.rank or 0,
                "total": len(self.players),
                "p": int(round(p.progress / self.distance * 1000)),
                "speed": round(p.speed, 2),
                "fin": p.finish_ms is not None,
                "ms": int(p.finish_ms) if p.finish_ms is not None else None,
            },
        }
