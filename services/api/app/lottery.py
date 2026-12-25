import asyncio
import math
import secrets
import time

from . import db
from .config import AVATARS, EVENT_CODE, HOST_EMPLOYEE_IDS, HOST_NAMES, LOTTERY_EXCLUDED, PRIZES, lottery_name, special_display_name
from .hub import Hub
from .sheep_scripts import SHEEP_SCRIPTS

PRIZE_MAP = {p["key"]: p for p in PRIZES}

# 一等奖奖品附属标题（手机端中奖全屏页一并展示）
FIRST_PRIZE_SUBS = {
    "小米内衣洗衣机": "永不甩柜 · 只甩干不甩柜",
    "美的扫地机 MR10": "永不查验 · 扫得干净查无可查",
    "苹果 AirPods 5": "利润拉满 · 音量拉满利润拉满",
    "华为 WATCH GT 7": "回款神速 · 抬腕即付回款神速",
}


def me_winner_payload(row: dict) -> dict:
    """发给中奖者本人手机端的中奖信息（只在他本人的连接上推送）。"""
    key = row.get("prize_key") or ""
    prize = PRIZE_MAP.get(key, {})
    items = prize.get("items") or []
    item = row.get("item") or (items[0]["name"] if len(items) == 1 else "")
    return {
        "prizeKey": key,
        "prizeName": prize.get("name") or key,
        "item": item,
        "sub": FIRST_PRIZE_SUBS.get(item, ""),
        "participantId": row.get("participant_id"),
        # 特等奖：3 个字母的抽奖短名补上姓氏展示（其他奖项保持原短名）
        "lotteryName": (
            special_display_name(row.get("employee_id") or "", row.get("lottery_name") or "")
            if key == "special"
            else (row.get("lottery_name") or "")
        ),
        "englishName": row.get("english_name") or "",
        "nickname": row.get("nickname") or "",
        "dept": row.get("dept") or "",
        "avatarKey": row.get("avatar_key") or "",
        "revealedAt": row.get("revealed_at") or "",
    }


def pname(p: dict) -> str:
    return (p.get("lottery_name") or "").strip() or (
        (p.get("english_name") or "").split()[0].upper()
    )


def is_lottery_excluded(p: dict) -> bool:
    """可签到、可参赛，但不进入任何奖品抽奖池（如主持人、颁奖嘉宾）。"""
    keys = {
        (p.get("employee_id") or "").strip().lower(),
        (p.get("lottery_name") or "").strip().lower(),
        (p.get("english_name") or "").strip().lower(),
        (p.get("nickname") or "").strip().lower(),
    }
    keys.discard("")
    return bool(keys & LOTTERY_EXCLUDED)


def expanded_items(prize: dict) -> list[str]:
    out: list[str] = []
    for it in prize.get("items") or []:
        out.extend([it["name"]] * int(it.get("qty", 0)))
    return out


def remaining_items(prize: dict, drawn: list[dict]) -> list[str]:
    """奖项奖品清单去掉已抽出（drawn 中带 item 的中奖者）后的剩余奖品条目。"""
    used: dict[str, int] = {}
    for w in drawn:
        name = w.get("item") or ""
        used[name] = used.get(name, 0) + 1
    out: list[str] = []
    for name in expanded_items(prize):
        if used.get(name, 0) > 0:
            used[name] -= 1
        else:
            out.append(name)
    return out


def public(p: dict) -> dict:
    out = {
        "id": p["id"],
        "nickname": p["nickname"],
        "englishName": p.get("english_name") or "",
        "lotteryName": pname(p),
        "dept": p.get("dept") or "",
        "avatarKey": p.get("avatar_key") or "",
        "groupName": p.get("group_name") or "",
        "item": p.get("item") or "",
    }
    if p.get("persona"):
        out["persona"] = p["persona"]
    if p.get("scriptId"):
        out["scriptId"] = p["scriptId"]
    if p.get("script"):
        out["script"] = p["script"]
    return out


def winner_public(w: dict) -> dict:
    return {
        "participantId": w["participant_id"],
        "prizeKey": w["prize_key"],
        "nickname": w["nickname"],
        "englishName": w["english_name"],
        "lotteryName": w["lottery_name"],
        "dept": w["dept"],
        "employeeId": w.get("employee_id") or "",
        "avatarKey": w["avatar_key"],
        "orderNo": w["order_no"],
        "item": w.get("item") or "",
        "createdAt": w.get("created_at") or "",
    }


class LotteryService:
    def __init__(self, hub: Hub, event_code: str = EVENT_CODE) -> None:
        self.hub = hub
        self.event_code = event_code
        self.status = "idle"  # idle | active | done
        self.prize_key: str | None = None
        self.winners: list[dict] = []
        self.pool: list[dict] = []
        self.third_scripts: list[dict] = []  # （旧三等奖脚本池，已停用）
        self.third_race: dict | None = None  # 三等奖「小羊赛跑」方案（配速、波动、冲线时间、主持人等）
        self.third_zones: list[dict] = []    # 三等奖观赛区啦啦队：未签到 / 特等奖 / 一等奖 / 二等奖
        self.started_at = 0.0
        # 一等奖「全场蓄力」：手机敲鼓，服务端聚合，满格才开下一字
        self.charge = {
            "open": False,
            "no": 0,
            "total": 0,
            "final": False,
            "taps": 0,
            "target": 0,
            "people": 0,
        }
        self._charge_people: set[int] = set()
        self._charge_buckets: dict[int, list[float]] = {}
        self._charge_started = 0.0
        self._charge_last_emit = 0.0
        self._charge_task: asyncio.Task | None = None
        self._charge_token = 0

    # ---------- pool ----------

    def all_winners(self) -> list[dict]:
        return [winner_public(w) for w in db.list_lottery_winners(self.event_code)]

    def eligible(self) -> list[dict]:
        taken = {w["participantId"] for w in self.all_winners()}
        return [
            p
            for p in db.list_participants(self.event_code)
            if p["id"] not in taken and not is_lottery_excluded(p)
        ]

    # ---------- first-prize charge ----------

    def charge_public(self) -> dict:
        c = self.charge
        return {
            "open": c["open"],
            "no": c["no"],
            "total": c["total"],
            "final": c["final"],
            "taps": c["taps"],
            "target": c["target"],
            "people": c["people"],
        }

    def hello_payload(self) -> dict:
        """发给手机端的最小抽奖状态：不含任何中奖信息。"""
        active_first = self.status == "active" and self.prize_key == "special"
        return {
            "status": self.status,
            "prizeKey": self.prize_key,
            "charge": self.charge_public() if active_first else None,
        }

    async def reveal_winners(self, prize_key: str, participant_ids: list[int] | None = None) -> int:
        """大屏正式揭晓某位/某批中奖者后调用：落库标记「已揭晓」并只推送中奖者本人手机。"""
        rows = db.mark_lottery_revealed(self.event_code, prize_key, participant_ids)
        for row in rows:
            await self.hub.send_to_pid(
                int(row["participant_id"]),
                {"type": "lottery.meWinner", "data": me_winner_payload(row)},
            )
        return len(rows)

    def pending_phone_winner(self, participant_id: int) -> dict | None:
        """该参与者有已揭晓但手机端还没展示过的中奖时返回，供重新打开 H5 时补弹一次。"""
        row = db.unacked_revealed_winner(self.event_code, participant_id)
        return me_winner_payload(row) if row else None

    async def open_charge(self, no: int, total: int, final: bool) -> tuple[bool, str]:
        if self.status != "active" or self.prize_key != "special":
            return False, "not_first"
        if self.charge["open"]:
            # 多个大屏同时开着时，重复开启不重置别人的蓄力
            return True, ""
        online = max(1, self.hub.online_h5())
        target = max(100, min(1400, online * 12))
        if final:
            target = int(target * 1.6)
        self.charge = {
            "open": True,
            "no": max(1, no),
            "total": max(1, total),
            "final": bool(final),
            "taps": 0,
            "target": target,
            "people": 0,
        }
        self._charge_people = set()
        self._charge_buckets = {}
        self._charge_started = time.monotonic()
        self._charge_last_emit = 0.0
        self._charge_token += 1
        token = self._charge_token
        await self.hub.broadcast({"type": "lottery.charge", "data": self.charge_public()})
        self._charge_task = asyncio.create_task(self._charge_timeout(token, final, online))
        return True, ""

    async def tap(self, participant_id: int, n: int) -> None:
        if not (self.charge["open"] and self.status == "active" and self.prize_key == "special"):
            return
        now = time.monotonic()
        bucket = self._charge_buckets.get(participant_id)
        if bucket is None:
            bucket = [now, 30.0]
            self._charge_buckets[participant_id] = bucket
        else:
            bucket[1] = min(30.0, bucket[1] + (now - bucket[0]) * 30.0)
            bucket[0] = now
        n = max(0, min(40, int(n)))
        n = min(n, int(bucket[1]))
        if n <= 0:
            return
        bucket[1] -= n

        self.charge["taps"] += n
        self._charge_people.add(participant_id)
        self.charge["people"] = len(self._charge_people)
        done = self.charge["taps"] >= self.charge["target"]

        if done or now - self._charge_last_emit >= 0.12:
            self._charge_last_emit = now
            await self.hub.broadcast(
                {"type": "lottery.charge", "data": self.charge_public()}
            )
        if done:
            await self._close_charge(auto=False)

    async def skip_charge(self) -> tuple[bool, str]:
        if not self.charge["open"]:
            return False, "not_open"
        await self._close_charge(auto=False, skipped=True)
        return True, ""

    async def close_charge(self) -> None:
        """静默收起蓄力（结算/重置时用），不触发开字。"""
        if not self.charge["open"]:
            return
        self._charge_token += 1
        self.charge["open"] = False
        task = self._charge_task
        self._charge_task = None
        if task and task is not asyncio.current_task():
            task.cancel()
        await self.hub.broadcast({"type": "lottery.charge", "data": self.charge_public()})

    async def _close_charge(self, auto: bool, skipped: bool = False) -> None:
        if not self.charge["open"]:
            return
        self._charge_token += 1
        self.charge["open"] = False
        task = self._charge_task
        self._charge_task = None
        if task and task is not asyncio.current_task():
            task.cancel()
        payload = {**self.charge_public(), "auto": auto, "skipped": skipped}
        await self.hub.broadcast({"type": "lottery.chargeDone", "data": payload})

    async def _charge_timeout(self, token: int, final: bool, online: int) -> None:
        # 人少或没人时别让大屏干等；人多给 13 秒（最后一字 20 秒）
        if online < 4:
            delay = 4.0 if final else 2.5
        else:
            delay = 20.0 if final else 13.0
        try:
            await asyncio.sleep(delay)
        except asyncio.CancelledError:
            return
        if token != self._charge_token or not self.charge["open"]:
            return
        await self._close_charge(auto=True)

    def snapshot(self, redact_active: bool = False) -> dict:
        """redact_active=True 用于总控：当前奖未揭晓前，不返回中奖名单。"""
        active = self.status == "active"
        hide = redact_active and active

        all_winners = self.all_winners()
        if hide:
            all_winners = [w for w in all_winners if w["prizeKey"] != self.prize_key]

        prizes = []
        for prize in PRIZES:
            pp = self._prize_public(prize)
            pws = [w for w in all_winners if w["prizeKey"] == prize["key"]]
            prizes.append(
                {
                    **pp,
                    "winners": pws,
                    # 动态名额为 0（例如尚无人签到时的幸运奖）不能算「已抽完」
                    "done": pp["count"] > 0 and len(pws) >= pp["count"],
                    "active": self.prize_key == prize["key"] and active,
                }
            )

        remaining = (
            max(0, len(self.pool) - len(self.winners))
            if active and self.prize_key == "lucky"
            else len(self.eligible())
        )
        current_winners = [public(p) for p in self.winners]
        # 特等奖：3 个字母的抽奖短名补上姓氏展示，保证四种揭晓特效全部出现（其余奖项保持原短名）
        if self.prize_key == "special":
            for pub, raw in zip(current_winners, self.winners):
                pub["lotteryName"] = special_display_name(
                    raw.get("employee_id") or "", pub.get("lotteryName") or ""
                )
        data = {
            "status": self.status,
            "prizeKey": self.prize_key,
            "prize": self._prize_public(PRIZE_MAP[self.prize_key]) if self.prize_key in PRIZE_MAP else None,
            "currentWinners": [] if hide else current_winners,
            "winners": all_winners,
            "prizes": prizes,
            "signedIn": db.count(self.event_code),
            "poolCount": remaining,
            "luckyTaken": len(self.winners)
            if active and self.prize_key == "lucky"
            else 0,
            "serverTime": int(time.time() * 1000),
        }
        if active and not hide and self.prize_key == "special":
            data["poolNames"] = [pname(p) for p in self.pool]
            data["charge"] = self.charge_public()
        if active and not hide and self.prize_key == "lucky":
            data["pool"] = [public(p) for p in self.pool]
            data["hosts"] = self._third_hosts()
        if active and not hide and self.prize_key == "second":
            # 二等奖：每次「开始」从尚未中奖的剩余名单与剩余奖品里现抽一对
            data["pool"] = [public(p) for p in self.eligible()]
            data["remainingItems"] = remaining_items(PRIZE_MAP["second"], self.winners)
        if active and not hide and self.prize_key == "third" and self.third_race:
            data["thirdRace"] = {**self.third_race, "zones": self.third_zones}
        return data

    # ---------- rounds ----------

    def _other_prizes_total(self) -> int:
        return sum(int(p["count"]) for p in PRIZES if p["key"] != "lucky")

    def _lucky_effective_count(self) -> int:
        """幸运奖（阳光普照）人数 = 尚未中奖人数；已开始时以实际名单为准。"""
        lw = [w for w in self.all_winners() if w["prizeKey"] == "lucky"]
        if self.prize_key == "lucky" and self.winners:
            return max(len(lw), len(self.winners))
        if lw:
            return len(lw)
        parts = [p for p in db.list_participants(self.event_code) if not is_lottery_excluded(p)]
        planned = len(parts) - self._other_prizes_total()
        if planned > 0:
            return planned
        return len(self.eligible())

    def _prize_public(self, prize: dict) -> dict:
        if prize["key"] != "lucky":
            return prize
        eff = self._lucky_effective_count()
        items = [{**it, "qty": eff} for it in prize.get("items") or []]
        return {**prize, "count": eff, "items": items}

    async def start(self, prize_key: str) -> tuple[bool, str]:
        prize = PRIZE_MAP.get(prize_key)
        if not prize:
            return False, "unknown_prize"
        if self.status == "active":
            return False, "active"
        if prize_key == "lucky":
            if any(w["prizeKey"] == "lucky" for w in self.all_winners()):
                return False, "already_done"
        elif len([w for w in self.all_winners() if w["prizeKey"] == prize_key]) >= prize["count"]:
            return False, "already_done"

        pool = self.eligible()
        if prize_key == "lucky":
            if not pool:
                return False, "not_enough"
        elif len(pool) < prize["count"]:
            return False, "not_enough"

        rng = secrets.SystemRandom()
        self.prize_key = prize_key
        self.pool = pool
        self.third_scripts = []
        self.third_race = None
        self.third_zones = []
        self.started_at = time.time()
        self._charge_token += 1
        self.charge["open"] = False

        if prize_key == "lucky":
            # 幸运奖 · 阳光普照：尚未中奖的人人一份羽博冰感手持制冷风扇，不再抽签
            rng.shuffle(pool)
            self.pool = pool
            self.winners = list(pool)
            for w in self.winners:
                w["item"] = "羽博冰感手持制冷风扇"
            if self.winners:
                db.add_lottery_winners(self.event_code, "lucky", self.winners)
        elif prize_key == "second":
            # 二等奖不预抽：每次点「开始」由 draw() 从未中奖剩余名单与剩余奖品中现抽一对
            self.pool = pool
            self.winners = []
        elif prize_key == "third":
            # 三等奖：小羊赛跑——已签到未中奖的人全员参赛，每只羊当场随机抽配速与途中波动，
            # 先冲过终点的前 22 名获奖；奖品随机分配
            self.pool = pool
            self.winners = []
            self._start_third_race(rng, prize)
        else:
            self.winners = rng.sample(pool, prize["count"])
            items = expanded_items(prize)
            if prize_key == "first":
                # 一等奖：奖品先不分配，由主持人连线决定谁拿哪件
                for w in self.winners:
                    w["item"] = ""
            else:
                rng.shuffle(items)
                for w, item in zip(self.winners, items):
                    w["item"] = item
            db.add_lottery_winners(self.event_code, prize_key, self.winners)

        self.status = "active"
        await self.hub.broadcast(
            {"type": "lottery.started", "data": self.snapshot()}, role="screen"
        )
        await self.hub.broadcast({"type": "lottery.round", "data": self.hello_payload()}, role="h5")
        return True, ""

    # ---------- third prize: sheep race ----------

    @staticmethod
    def _race_pos(t: float, v: float, a: float, b: float, w1: float, w2: float, p1: float, p2: float) -> float:
        return v * (
            t
            + a / w1 * (math.cos(p1) - math.cos(w1 * t + p1))
            + b / w2 * (math.cos(p2) - math.cos(w2 * t + p2))
        )

    @classmethod
    def _race_finish_time(cls, v: float, a: float, b: float, w1: float, w2: float, p1: float, p2: float) -> float:
        lo, hi = 0.0, 6.0
        while cls._race_pos(hi, v, a, b, w1, w2, p1, p2) < 1.0 and hi < 240.0:
            hi *= 2
        for _ in range(44):
            mid = (lo + hi) / 2
            if cls._race_pos(mid, v, a, b, w1, w2, p1, p2) >= 1.0:
                hi = mid
            else:
                lo = mid
        return hi

    def _third_hosts(self) -> dict:
        hosts: dict = {}
        target_by_eid = {v.lower(): who for who, v in HOST_EMPLOYEE_IDS.items()}
        for row in db.list_participants(self.event_code):
            eid = (row.get("employee_id") or "").lower()
            who = target_by_eid.get(eid)
            if who:
                hosts[who] = {
                    "employeeId": eid,
                    "lotteryName": pname(row),
                    "nickname": row.get("nickname") or "",
                    "avatarKey": row.get("avatar_key") or "",
                }
        for who, fallback in HOST_NAMES.items():
            if who not in hosts:
                hosts[who] = {
                    "employeeId": HOST_EMPLOYEE_IDS[who],
                    "lotteryName": fallback,
                    "nickname": "",
                    "avatarKey": AVATARS[0]["key"],
                }
        return hosts

    def _build_third_zones(self) -> list[dict]:
        """三等奖观赛区啦啦队：未签到 / 特等奖 / 一等奖 / 二等奖。"""
        employees = db.list_employees()
        signed = {(p.get("employee_id") or "").lower() for p in db.list_participants(self.event_code)}
        not_signed = []
        for idx, e in enumerate(employees):
            if (e["id"] or "").lower() in signed:
                continue
            av = AVATARS[idx % len(AVATARS)]
            not_signed.append(
                {
                    "memberKey": f"emp:{e['id']}",
                    "participantId": None,
                    "lotteryName": (e.get("lotteryName") or lottery_name(e.get("en") or "") or e.get("en") or "").upper(),
                    "nickname": e.get("cn") or "",
                    "dept": e.get("dept") or "",
                    "avatarKey": av["key"],
                }
            )
        # NPC 观赛区：固定为默认的 12 只 NPC 小羊（福/禄/寿/喜/财/安/顺/旺/祥/瑞/春/年），只支持系统自动弹幕
        npc_zone_members = [
            {
                "memberKey": f"npc:{av['key']}",
                "participantId": None,
                "lotteryName": av["name"],
                "nickname": "NPC 啦啦队",
                "dept": "",
                "avatarKey": av["key"],
                "npc": True,
            }
            for av in AVATARS[:12]
        ]
        # 未签到 / 一等奖 / 二等奖：成员只由真实名单产生（不放 NPC），支持系统弹幕 + 本人 H5 气泡弹幕
        zones = [
            {"key": "notSigned", "title": "未签到", "members": not_signed},
            {"key": "npc", "title": "NPC", "members": npc_zone_members},
        ]
        all_w = self.all_winners()
        for key, title in (("first", "一等奖"), ("second", "二等奖")):
            rows = [w for w in all_w if w["prizeKey"] == key]
            zones.append(
                {
                    "key": key,
                    "title": title,
                    "members": [
                        {
                            "memberKey": f"p:{w['participantId']}",
                            "participantId": w["participantId"],
                            "lotteryName": w["lotteryName"],
                            "nickname": w["nickname"],
                            "dept": w["dept"],
                            "avatarKey": w["avatarKey"],
                        }
                        for w in rows
                    ],
                }
            )
        return zones

    def _start_third_race(self, rng: secrets.SystemRandom, prize: dict) -> None:
        count = int(prize["count"])
        pool = self.pool
        racers = []
        for p in pool:
            row = dict(p)
            # 每场随机配速：速度向慢端偏斜（u^5），让 22 位获奖者的冲线时间拉开到约 21～54 秒，
            # 整场约 53 秒（在约 40 秒基础上再拉长 13 秒），不会几秒内扎堆冲线（每场重新抽，靠加密随机）
            v = 0.0128 + (0.0498 - 0.0128) * (rng.random() ** 5)
            a = 0.08 + rng.random() * 0.16          # 途中随机加速/减速波动 1
            b = 0.06 + rng.random() * 0.13          # 波动 2
            w1 = 0.6 + rng.random() * 1.8
            w2 = 1.1 + rng.random() * 2.4
            p1 = rng.random() * math.tau
            p2 = rng.random() * math.tau
            t = self._race_finish_time(v, a, b, w1, w2, p1, p2)
            row["_race"] = {"v": v, "a": a, "b": b, "w1": w1, "w2": w2, "p1": p1, "p2": p2, "finishTime": t}
            racers.append(row)
        racers.sort(key=lambda r: r["_race"]["finishTime"])
        items = expanded_items(prize)
        rng.shuffle(items)
        winners = racers[:count]
        for w, item in zip(winners, items):
            w["item"] = item
        db.add_lottery_winners(self.event_code, "third", winners)
        self.winners = winners
        end_time = winners[-1]["_race"]["finishTime"]
        racer_payload = []
        for rank, r in enumerate(racers, 1):
            rp = r["_race"]
            racer_payload.append(
                {
                    "id": r["id"],
                    "lotteryName": pname(r),
                    "nickname": r.get("nickname") or "",
                    "englishName": r.get("english_name") or "",
                    "dept": r.get("dept") or "",
                    "avatarKey": r.get("avatar_key") or "",
                    "finishTime": round(rp["finishTime"], 3),
                    "v": rp["v"],
                    "a": rp["a"],
                    "b": rp["b"],
                    "w1": rp["w1"],
                    "w2": rp["w2"],
                    "p1": rp["p1"],
                    "p2": rp["p2"],
                }
            )
        self.third_race = {
            "endTime": round(end_time, 3),
            "winners": count,
            "racerCount": len(racers),
            "racers": racer_payload,
            "hosts": self._third_hosts(),
        }
        self.third_zones = self._build_third_zones()

    def cheer_zone_of(self, participant_id: int) -> str | None:
        if not (self.status == "active" and self.prize_key == "third"):
            return None
        for z in self.third_zones:
            for m in z["members"]:
                if m.get("participantId") == participant_id:
                    return z["key"]
        return None

    async def relay_cheer(self, participant: dict, text: str) -> bool:
        """观赛区啦啦队本人用手机发助威气泡：校验是否在某个观赛区，广播到大屏。"""
        pid = participant.get("id")
        if pid is None:
            return False
        zone = self.cheer_zone_of(int(pid))
        if not zone:
            return False
        text = (text or "").strip()[:30]
        if not text:
            return False
        payload = {
            "participantId": int(pid),
            "zone": zone,
            "lotteryName": participant.get("lotteryName") or participant.get("englishName") or "",
            "nickname": participant.get("nickname") or "",
            "avatarKey": participant.get("avatarKey") or "",
            "text": text,
            "ts": int(time.time() * 1000),
        }
        await self.hub.broadcast({"type": "lottery.cheer", "data": payload}, role="screen")
        return True

    async def draw(self) -> tuple[bool, str, dict | None]:
        """二等奖单次现抽：从未中奖的剩余名单里随机抽 1 人、从剩余奖品里随机抽 1 件，落库并广播。"""
        if self.status != "active" or self.prize_key != "second":
            return False, "not_second", None
        prize = PRIZE_MAP["second"]
        if len(self.winners) >= prize["count"]:
            return False, "already_done", None
        pool = self.eligible()
        items = remaining_items(prize, self.winners)
        if not pool or not items:
            return False, "empty", None
        rng = secrets.SystemRandom()
        winner = dict(rng.choice(pool))
        winner["item"] = rng.choice(items)
        db.add_lottery_winners(self.event_code, "second", [winner])
        self.winners.append(winner)
        payload = {
            "winner": public(winner),
            "item": winner["item"],
            "drawn": len(self.winners),
            "remaining": max(0, prize["count"] - len(self.winners)),
        }
        await self.hub.broadcast(
            {"type": "lottery.drawn", "data": self.snapshot()}, role="screen"
        )
        return True, "", payload

    async def connect_result(self, pairs: list[dict]) -> tuple[bool, str]:
        """一等奖连线结果：4 位已锁定中奖者与 4 件奖品一一对应，落库并结束本轮。"""
        if self.status != "active" or self.prize_key != "first":
            return False, "not_first"
        prize = PRIZE_MAP["first"]
        winner_by_id = {p["id"]: p for p in self.winners}
        item_list = expanded_items(prize)
        seen_people: set[int] = set()
        seen_items: set[str] = set()
        cleaned: list[tuple[int, str]] = []
        for pair in pairs or []:
            try:
                pid = int(pair.get("participantId"))
            except (TypeError, ValueError):
                return False, "bad_pairs"
            item = str(pair.get("item") or "").strip()
            if pid not in winner_by_id or pid in seen_people:
                return False, "bad_pairs"
            if item not in item_list or item in seen_items:
                return False, "bad_pairs"
            seen_people.add(pid)
            seen_items.add(item)
            cleaned.append((pid, item))
        if len(seen_people) != len(self.winners) or len(seen_items) != len(item_list):
            return False, "bad_pairs"
        for pid, item in cleaned:
            winner_by_id[pid]["item"] = item
        db.set_lottery_items(self.event_code, "first", cleaned)
        # 兜底：4 对全部揭晓后把本奖项全部标记已揭晓并推给还没被推送过的中奖者本人手机
        await self.reveal_winners("first", None)
        await self.close_charge()
        self.status = "done"
        await self.hub.broadcast(
            {"type": "lottery.finished", "data": self.snapshot()}, role="screen"
        )
        await self.hub.broadcast({"type": "lottery.round", "data": self.hello_payload()}, role="h5")
        return True, ""

    async def finish(self) -> tuple[bool, str]:
        if self.status != "active":
            return False, "not_active"
        await self.close_charge()
        if self.prize_key:
            # 兜底：本轮结束前把本奖项全部标记已揭晓（正常流程中每位中奖者揭晓时已逐位推送）
            await self.reveal_winners(self.prize_key, None)
        self.status = "done"
        await self.hub.broadcast(
            {"type": "lottery.finished", "data": self.snapshot()}, role="screen"
        )
        await self.hub.broadcast({"type": "lottery.round", "data": self.hello_payload()}, role="h5")
        return True, ""

    async def reset(self) -> None:
        await self.close_charge()
        db.clear_lottery(self.event_code)
        self.status = "idle"
        self.prize_key = None
        self.winners = []
        self.pool = []
        self.third_scripts = []
        self.third_race = None
        self.third_zones = []
        self._charge_people = set()
        self._charge_buckets = {}
        await self.hub.broadcast(
            {"type": "lottery.reset", "data": self.snapshot()}, role="screen"
        )
        await self.hub.broadcast({"type": "lottery.round", "data": self.hello_payload()}, role="h5")

    async def leap(self) -> tuple[bool, str, dict | None]:
        """祥羊跃羊门：主持人不指定人，服务端从剩余签到里等概率随机放出一位。"""
        if self.status != "active" or self.prize_key != "lucky":
            return False, "not_lucky", None
        taken = {p["id"] for p in self.winners}
        remaining = [p for p in self.pool if p["id"] not in taken]
        if not remaining:
            return False, "empty", None
        target = secrets.SystemRandom().choice(remaining)
        return await self.grab(target["id"])

    async def grab(self, participant_id: int) -> tuple[bool, str, dict | None]:
        if self.status != "active" or self.prize_key != "lucky":
            return False, "not_lucky", None
        prize = PRIZE_MAP["lucky"]
        target = next((p for p in self.pool if p["id"] == participant_id), None)
        if not target:
            return False, "not_in_pool", None
        if any(p["id"] == participant_id for p in self.winners):
            return False, "already_taken", None

        target["item"] = (expanded_items(prize) or [""])[0]
        db.add_lottery_winners(self.event_code, "lucky", [target])
        self.winners.append(target)
        ok = len(self.winners) >= prize["count"]
        if ok:
            self.status = "done"

        payload = {
            "winner": public(target),
            "luckyTaken": len(self.winners),
            "prizeCount": prize["count"],
            "remaining": max(0, len(self.pool) - len(self.winners)),
            "snapshot": self.snapshot(),
        }
        await self.hub.broadcast({"type": "lottery.lucky", "data": payload}, role="screen")
        if ok:
            await self.hub.broadcast(
                {"type": "lottery.finished", "data": self.snapshot()}, role="screen"
            )
        return True, "", payload
