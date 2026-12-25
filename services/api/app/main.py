import asyncio
import csv
import io
import math
import re
import time
from collections import deque
from contextlib import asynccontextmanager, suppress
from datetime import datetime, timedelta, timezone
from typing import Optional
from urllib.parse import quote

import qrcode
from fastapi import FastAPI, HTTPException, Query, WebSocket, WebSocketDisconnect
from fastapi.responses import Response
from pydantic import BaseModel
from qrcode.image.svg import SvgPathImage

from . import db
from .config import (
    AVATARS,
    DEPTS,
    EVENT,
    EVENT_CODE,
    PRIZES,
    h5_base_url,
)
from .engine import RaceEngine
from .hub import Hub
from .lottery import LotteryService, is_lottery_excluded, me_winner_payload

LIVE_CODE = EVENT_CODE
TEST_CODE = f"{EVENT_CODE}_TEST"


class Environment:
    """一套独立的活动运行环境（现场正式 / 测试沙盒），各自拥有阶段、竞速、抽奖、WebSocket 连接池与 data event_code。"""

    def __init__(self, mode: str, event_code: str) -> None:
        self.mode = mode
        self.event_code = event_code
        self.stage = "warmup"
        self.hub = Hub()
        self.engine = RaceEngine(self.hub)
        self.lottery = LotteryService(self.hub, event_code)


envs: dict[str, Environment] = {
    "live": Environment("live", LIVE_CODE),
    "test": Environment("test", TEST_CODE),
}
_active = {"mode": "live"}


def active_env() -> Environment:
    return envs[_active["mode"]]


def env_by_code(code: str) -> Optional[Environment]:
    if code == LIVE_CODE:
        return envs["live"]
    if code == TEST_CODE:
        return envs["test"]
    return None


DANMAKU_MAX_LEN = 30
DANMAKU_COOLDOWN = 8.0
DANMAKU_GLOBAL_PER_SEC = 8
_danmaku_last: dict[int, float] = {}
_danmaku_global: deque[float] = deque()


@asynccontextmanager
async def lifespan(_: FastAPI):
    db.init_db()
    tasks = [asyncio.create_task(env.engine.run()) for env in envs.values()]
    try:
        yield
    finally:
        for t in tasks:
            t.cancel()
        for t in tasks:
            with suppress(asyncio.CancelledError):
                await t


app = FastAPI(title="祥羊献瑞 · 年会互动系统", lifespan=lifespan)


class SigninIn(BaseModel):
    eventCode: str = EVENT_CODE
    employeeId: str
    avatarKey: str = AVATARS[0]["key"]
    deviceId: str


class StageIn(BaseModel):
    stage: str


class StartIn(BaseModel):
    botTarget: int = 12


class DanmakuIn(BaseModel):
    token: str
    content: str


class LotteryStartIn(BaseModel):
    prizeKey: str


class ConnectPairIn(BaseModel):
    participantId: int
    item: str


class ConnectResultIn(BaseModel):
    pairs: list[ConnectPairIn]


class ChargeIn(BaseModel):
    action: str = "open"  # open | skip | close
    no: int = 0
    total: int = 0
    final: bool = False


class ManualSigninIn(BaseModel):
    employeeId: str


class RevealWinnersIn(BaseModel):
    prizeKey: str
    participantIds: list[int] = []


class WinnerAckIn(BaseModel):
    token: str


class ModeIn(BaseModel):
    mode: str


def chinese_name_pinyin(cn: str, en: str) -> str:
    """特等奖「天降素材」用的英文名+中文姓氏拼音，如 示例姓名 / ALEX → ALEX SHILI。"""
    text = (cn or "").strip()
    en_clean = (en or "").strip()
    if not any("一" <= ch <= "鿿" for ch in text):
        # 非中文名（如 DEMO NAME）：取英文名 + 姓氏/名字
        words = [w for w in text.split() if w]
        if en_clean and len(words) >= 2:
            return f"{en_clean} {words[0].capitalize()}"
        return en_clean or text
    try:
        from pypinyin import Style, lazy_pinyin

        parts = lazy_pinyin(text, style=Style.NORMAL)
    except Exception:
        return en_clean or text
    if not parts:
        return en_clean or text
    surname_fix = {"曾": "Zeng", "覃": "Qin"}
    surname = surname_fix.get(text[0], parts[0].capitalize())
    full_pinyin = "".join(parts).lower()
    if en_clean and en_clean.lower() == full_pinyin:
        # 英文名本身就是中文全名拼音（如 ALEX SHILI），不重复加姓氏
        return en_clean
    if en_clean:
        # 英文名里已含姓氏（如 ALEX SHILI）时不重复追加
        if surname.lower() in [w.lower() for w in en_clean.split()]:
            return en_clean
        return f"{en_clean} {surname}"
    given = "".join(parts[1:]) if len(parts) > 1 else ""
    given = given[:1].upper() + given[1:]
    return f"{surname} {given}".strip()


def env_event(env: Environment) -> dict:
    ev = dict(EVENT)
    ev["code"] = env.event_code
    if env.mode == "test":
        ev["name"] = f"{EVENT['name']}（测试彩排）"
    return ev


def config_payload(env: Optional[Environment] = None) -> dict:
    env = env or active_env()
    return {
        "event": env_event(env),
        "h5Url": h5_base_url(),
        "avatars": AVATARS,
        "depts": DEPTS,
        "stage": env.stage,
        "mode": env.engine.mode,
        "systemMode": env.mode,
        "counts": {
            "signin": db.count(env.event_code),
            "online": env.hub.online_h5(),
        },
        "race": env.engine.snapshot(),
    }


def screen_payload(env: Optional[Environment] = None) -> dict:
    env = env or active_env()
    return {
        "config": config_payload(env),
        "participants": [db.public(r) for r in db.list_participants(env.event_code)],
        "lottery": env.lottery.snapshot(),
    }


@app.get("/api/health")
async def health():
    env = active_env()
    return {
        "ok": True,
        "mode": env.mode,
        "stage": env.stage,
        "race": env.engine.state,
        "clients": len(env.hub.clients),
    }


@app.get("/api/config")
async def get_config():
    return {"ok": True, "data": config_payload()}


@app.get("/api/screen/state")
async def get_screen_state():
    return {"ok": True, "data": screen_payload()}


@app.get("/api/employees")
async def get_employees():
    employees = db.list_employees()
    for e in employees:
        e["pinyin"] = chinese_name_pinyin(e.get("cn") or "", e.get("en") or "")
    return {"ok": True, "data": {"employees": employees}}


@app.post("/api/signin")
async def signin(body: SigninIn):
    target = env_by_code(body.eventCode)
    if target is None:
        raise HTTPException(status_code=400, detail="活动不存在")
    if target.mode != _active["mode"]:
        now_word = "测试模式" if _active["mode"] == "test" else "现场模式"
        raise HTTPException(status_code=400, detail=f"当前为{now_word}，请重新扫码进入")

    device_id = body.deviceId.strip()
    if not (8 <= len(device_id) <= 100):
        raise HTTPException(status_code=400, detail="设备标识无效")

    employee = db.get_employee(body.employeeId.strip())
    if not employee:
        raise HTTPException(status_code=400, detail="名单里没有这个人，请联系现场工作人员")

    avatar_keys = {a["key"] for a in AVATARS}
    avatar_key = body.avatarKey if body.avatarKey in avatar_keys else AVATARS[0]["key"]

    row, created, error = db.signin_employee(
        target.event_code, employee, avatar_key, device_id
    )
    if error == "device_taken":
        raise HTTPException(status_code=409, detail="这台手机已经签到过其他同事")
    if row is None:
        raise HTTPException(status_code=409, detail="签到冲突，请联系现场工作人员")

    public = db.public(row)
    if created:
        await target.hub.broadcast({"type": "signin.new", "data": public}, role="screen")
        await target.hub.broadcast(
            {"type": "signin.count", "data": {"count": db.count(target.event_code)}}
        )

    return {
        "ok": True,
        "data": {
            "participant": public,
            "token": row["token"],
            "existing": not created,
        },
    }


@app.post("/api/danmaku")
async def send_danmaku(body: DanmakuIn):
    row = db.by_token(body.token)
    if not row:
        raise HTTPException(status_code=401, detail="签到已失效，请重新扫码")
    target = env_by_code(row.get("event_code") or "") or active_env()

    text = re.sub(r"\s+", " ", body.content).strip()
    if not (1 <= len(text) <= DANMAKU_MAX_LEN):
        raise HTTPException(status_code=400, detail="弹幕需 1–30 个字")
    if any(ord(ch) < 32 for ch in text):
        raise HTTPException(status_code=400, detail="弹幕包含非法字符")

    now = time.monotonic()
    last = _danmaku_last.get(row["id"], 0.0)
    wait = DANMAKU_COOLDOWN - (now - last)
    if wait > 0:
        raise HTTPException(
            status_code=429, detail=f"发得太快了，{math.ceil(wait)} 秒后再试"
        )

    while _danmaku_global and now - _danmaku_global[0] > 1.0:
        _danmaku_global.popleft()
    if len(_danmaku_global) >= DANMAKU_GLOBAL_PER_SEC:
        raise HTTPException(status_code=429, detail="弹幕太火爆，稍等一秒")

    drow = db.add_danmaku(target.event_code, row["id"], text)
    _danmaku_last[row["id"]] = now
    _danmaku_global.append(now)

    display_name = (
        (row.get("lottery_name") or "").strip()
        or (
            (row.get("english_name") or "").split()[0].upper()
            if row.get("english_name")
            else ""
        )
        or row["nickname"]
    )
    public = {
        "id": drow["id"],
        "participantId": row["id"],
        "nickname": display_name,
        "avatarKey": row["avatar_key"],
        "content": text,
        "createdAt": drow["created_at"],
    }
    await target.hub.broadcast({"type": "danmaku.new", "data": public}, role="screen")
    return {"ok": True, "data": {"danmaku": public}}


@app.get("/api/qr")
async def qr(url: str = Query(..., max_length=500)):
    image = qrcode.make(url, image_factory=SvgPathImage, box_size=10, border=2)
    buf = io.BytesIO()
    image.save(buf)
    return Response(
        content=buf.getvalue(),
        media_type="image/svg+xml",
        headers={"Cache-Control": "no-store"},
    )


# ---------- dev control (prototype only; admin auth comes with the admin app) ----------

@app.get("/api/control/state")
async def control_state():
    env = active_env()
    participants = [db.public(r) for r in db.list_participants(env.event_code)]
    by_employee = {
        p["employeeId"]: p for p in participants if p.get("employeeId")
    }
    roster = []
    pool_members = []
    not_signed = []
    excluded_members = []
    for employee in db.list_employees():
        participant = by_employee.get(employee["id"])
        excluded = is_lottery_excluded(
            {
                "employee_id": employee["id"],
                "lottery_name": employee.get("lotteryName") or "",
                "english_name": employee.get("en") or "",
                "nickname": employee.get("cn") or "",
            }
        )
        if participant is not None and not excluded:
            excluded = is_lottery_excluded(participant)
        in_pool = participant is not None and not excluded
        entry = {
            **employee,
            "signedIn": participant is not None,
            "participant": participant,
            "excluded": excluded,
            "inPool": in_pool,
        }
        roster.append(entry)
        if participant is None:
            not_signed.append(entry)
        elif excluded:
            excluded_members.append(entry)
        else:
            pool_members.append(entry)
    return {
        "ok": True,
        "data": {
            "stage": env.stage,
            "mode": env.engine.mode,
            "systemMode": env.mode,
            "eventCode": env.event_code,
            "h5Url": h5_base_url(),
            "race": env.engine.snapshot(),
            "counts": {
                "signin": len(participants),
                "online": env.hub.online_h5(),
                "screen": env.hub.screen_count(),
            },
            "participants": participants,
            "roster": roster,
            "poolMembers": pool_members,
            "notSigned": not_signed,
            "excludedMembers": excluded_members,
            "lottery": env.lottery.snapshot(redact_active=True),
        },
    }


@app.post("/api/control/mode")
async def control_mode(body: ModeIn):
    """切换 现场模式（正式抽奖）/ 测试模式（独立测试沙盒）。"""
    if body.mode not in envs:
        raise HTTPException(status_code=400, detail="未知模式")
    cur = active_env()
    if body.mode == cur.mode:
        return {"ok": True, "data": {"mode": cur.mode, "stage": cur.stage}}
    if cur.engine.state in ("countdown", "running", "settling"):
        raise HTTPException(status_code=409, detail="当前模式正在竞速中，请先结束或重置后再切换")
    if cur.lottery.status == "active":
        raise HTTPException(status_code=409, detail="当前模式正在抽奖中，请先结束或重置后再切换")
    # 还停留在「选手入场」阶段（尚未倒计时）时，切换模式/环节自动取消入场并回到暖场
    if cur.engine.state == "ready":
        await cur.engine.reset()
        cur.stage = "warmup"
    _active["mode"] = body.mode
    new_env = active_env()
    payload = {"type": "mode.changed", "data": {"mode": new_env.mode}}
    await cur.hub.broadcast(payload, role="screen")
    if new_env is not cur:
        await new_env.hub.broadcast(payload, role="screen")
    return {"ok": True, "data": {"mode": new_env.mode, "stage": new_env.stage}}


CST = timezone(timedelta(hours=8))


def _winner_export_csv(env: Environment, prize_keys: list[str]) -> bytes:
    """按奖项导出中奖名单 CSV（UTF-8 BOM，Excel 直接打开不乱码）。"""
    prize_by_key = {p["key"]: p for p in PRIZES}
    all_rows = db.list_lottery_winners(env.event_code)
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(
        ["奖项", "序号", "抽奖短名", "英文名", "中文名", "部门", "工号", "奖品", "中奖时间"]
    )
    for key in prize_keys:
        prize = prize_by_key.get(key)
        if not prize:
            continue
        rows = [r for r in all_rows if r["prize_key"] == key]
        rows.sort(key=lambda r: (r.get("order_no") or 0, r["id"]))
        fallback_item = prize["items"][0]["name"] if len(prize.get("items") or []) == 1 else ""
        for index, r in enumerate(rows, 1):
            raw_ts = r.get("created_at") or ""
            try:
                ts = datetime.fromisoformat(raw_ts).astimezone(CST).strftime("%Y-%m-%d %H:%M:%S")
            except Exception:
                ts = raw_ts
            writer.writerow(
                [
                    prize["name"],
                    r.get("order_no") or index,
                    r.get("lottery_name") or r.get("english_name") or "",
                    r.get("english_name") or "",
                    r.get("nickname") or "",
                    r.get("dept") or "",
                    r.get("employee_id") or "",
                    r.get("item") or fallback_item,
                    ts,
                ]
            )
    return ("﻿" + buf.getvalue()).encode("utf-8")


@app.get("/api/control/export/winners")
async def control_export_winners(prizeKey: str = Query("all")):
    env = active_env()
    valid_keys = [p["key"] for p in PRIZES]
    if prizeKey != "all" and prizeKey not in valid_keys:
        raise HTTPException(status_code=400, detail="未知奖项")

    snap = env.lottery.snapshot(redact_active=True)
    prize_state = {p["key"]: p for p in snap["prizes"]}
    if prizeKey == "all":
        # 全部导出只包含已揭晓完成的奖项，正在开奖的奖项不导出（避免提前泄露名单）
        keys = [k for k in valid_keys if prize_state.get(k, {}).get("winners")]
        label = "全部奖项"
    else:
        st = prize_state.get(prizeKey, {})
        if st.get("active"):
            raise HTTPException(status_code=409, detail="该奖项正在开奖，请等大屏揭晓完成后再导出")
        if not st.get("winners"):
            raise HTTPException(status_code=400, detail="该奖项暂无已揭晓的中奖记录")
        keys = [prizeKey]
        label = st.get("name") or prizeKey

    if not keys:
        raise HTTPException(status_code=400, detail="暂无已揭晓的中奖记录，无法导出")

    content = _winner_export_csv(env, keys)
    prefix = "测试中奖名单" if env.mode == "test" else "中奖名单"
    ascii_name = "winners_all.csv" if prizeKey == "all" else f"winners_{prizeKey}.csv"
    if env.mode == "test":
        ascii_name = "test_" + ascii_name
    utf8_name = quote(f"{prefix}_{label}.csv")
    headers = {
        "Content-Disposition": f"attachment; filename=\"{ascii_name}\"; filename*=UTF-8''{utf8_name}",
        "Cache-Control": "no-store",
    }
    return Response(content=content, media_type="text/csv; charset=utf-8", headers=headers)


@app.post("/api/control/stage")
async def control_stage(body: StageIn):
    if body.stage not in ("warmup", "game"):
        raise HTTPException(status_code=400, detail="未知环节")
    env = active_env()
    if env.lottery.status == "active":
        raise HTTPException(status_code=409, detail="抽奖进行中，请先完成或重置本轮抽奖")
    if env.engine.state in ("countdown", "running", "settling"):
        raise HTTPException(status_code=409, detail="竞速进行中，请先等待结束或重置本场")
    # 处于「选手入场」尚未倒计时：直接取消入场，回到暖场
    if env.engine.state == "ready":
        await env.engine.reset()
    env.stage = body.stage
    await env.hub.broadcast({"type": "stage.changed", "data": {"stage": body.stage}})
    return {"ok": True, "data": {"stage": body.stage}}


@app.post("/api/control/race/start")
async def control_start(body: StartIn):
    env = active_env()
    humans = db.list_participants(env.event_code)
    ok, error = await env.engine.start(humans, max(0, min(40, body.botTarget)))
    if not ok:
        if error == "race_in_progress":
            raise HTTPException(status_code=409, detail="比赛正在进行中")
        raise HTTPException(status_code=400, detail="没有参赛者")

    env.stage = "game"
    await env.hub.broadcast({"type": "stage.changed", "data": {"stage": "game"}})
    return {"ok": True, "data": env.engine.snapshot()}


@app.post("/api/control/race/go")
async def control_race_go():
    env = active_env()
    ok, error = await env.engine.go()
    if not ok:
        if error == "not_ready":
            raise HTTPException(status_code=409, detail="当前不在选手入场阶段")
        raise HTTPException(status_code=400, detail="无法开始倒计时")
    env.stage = "game"
    return {"ok": True, "data": env.engine.snapshot()}


@app.post("/api/control/race/reset")
async def control_reset():
    env = active_env()
    await env.engine.reset()
    return {"ok": True, "data": env.engine.snapshot()}


@app.post("/api/control/lottery/start")
async def control_lottery_start(body: LotteryStartIn):
    env = active_env()
    if env.engine.state in ("countdown", "running", "settling"):
        raise HTTPException(status_code=409, detail="竞速进行中，请先等待结束或重置本场")
    # 选手入场阶段（未倒计时）可直接开始抽奖：自动取消入场并回到暖场，若开奖人数不足也保持暖场而不是卡在竞速
    if env.engine.state == "ready":
        await env.engine.reset()
        if env.stage == "game":
            env.stage = "warmup"
    ok, error = await env.lottery.start(body.prizeKey)
    if not ok:
        detail = {
            "active": "已有抽奖正在进行",
            "already_done": "该奖项已经抽完",
            "not_enough": "已签到人数不足，无法开奖",
            "unknown_prize": "未知奖项",
        }.get(error, "无法开始抽奖")
        raise HTTPException(status_code=409 if error in ("active", "already_done") else 400, detail=detail)

    env.stage = "lottery"
    await env.hub.broadcast({"type": "stage.changed", "data": {"stage": "lottery"}})
    return {"ok": True, "data": env.lottery.snapshot(redact_active=True)}


@app.post("/api/control/lottery/charge")
async def control_lottery_charge(body: ChargeIn):
    env = active_env()
    if body.action == "open":
        ok, error = await env.lottery.open_charge(body.no, body.total, body.final)
        if not ok:
            raise HTTPException(status_code=409, detail="当前不是一等奖抽奖")
        return {"ok": True, "data": env.lottery.charge_public()}
    if body.action == "skip":
        ok, error = await env.lottery.skip_charge()
        if not ok:
            raise HTTPException(status_code=409, detail="当前没有进行中的蓄力")
        return {"ok": True, "data": env.lottery.charge_public()}
    if body.action == "close":
        await env.lottery.close_charge()
        return {"ok": True, "data": env.lottery.charge_public()}
    raise HTTPException(status_code=400, detail="未知操作")


@app.post("/api/control/lottery/draw")
async def control_lottery_draw():
    env = active_env()
    ok, error, payload = await env.lottery.draw()
    if not ok:
        detail = {
            "not_second": "当前不是二等奖抽奖",
            "already_done": "二等奖已经抽完",
            "empty": "没有可抽取的剩余名单或奖品",
        }.get(error, "无法抽取")
        raise HTTPException(status_code=409, detail=detail)
    return {"ok": True, "data": payload}


@app.post("/api/control/lottery/connect_result")
async def control_lottery_connect_result(body: ConnectResultIn):
    env = active_env()
    ok, error = await env.lottery.connect_result([p.model_dump() for p in body.pairs])
    if not ok:
        detail = "连线结果无效" if error == "bad_pairs" else "当前不是一等奖抽奖"
        raise HTTPException(status_code=409, detail=detail)
    return {"ok": True, "data": env.lottery.snapshot(redact_active=True)}


@app.post("/api/control/lottery/finish")
async def control_lottery_finish():
    env = active_env()
    ok, error = await env.lottery.finish()
    if not ok:
        raise HTTPException(status_code=409, detail="当前没有进行中的抽奖")
    return {"ok": True, "data": env.lottery.snapshot(redact_active=True)}


@app.post("/api/control/lottery/reset")
async def control_lottery_reset():
    env = active_env()
    await env.lottery.reset()
    env.stage = "warmup"
    await env.hub.broadcast({"type": "stage.changed", "data": {"stage": "warmup"}})
    return {"ok": True, "data": env.lottery.snapshot(redact_active=True)}


@app.post("/api/control/lottery/reveal")
async def control_lottery_reveal(body: RevealWinnersIn):
    """大屏正式揭晓中奖者时调用：标记已揭晓，并只给中奖者本人手机推送全屏中奖信息。"""
    if body.prizeKey not in ("special", "first", "second", "third", "lucky"):
        raise HTTPException(status_code=400, detail="未知奖项")
    env = active_env()
    count = await env.lottery.reveal_winners(body.prizeKey, body.participantIds)
    return {"ok": True, "data": {"revealed": count}}


@app.post("/api/lottery/winner_ack")
async def lottery_winner_ack(body: WinnerAckIn):
    """手机端中奖全屏页已展示过一次，确认后不再重复补弹。"""
    row = db.by_token((body.token or "").strip())
    if row:
        target = env_by_code(row.get("event_code") or "")
        if target is not None:
            db.ack_phone_winner(target.event_code, row["id"])
    return {"ok": True}


@app.get("/api/lottery/me")
async def lottery_me(token: str = Query("")):
    """本人已揭晓的中奖记录（H5「我的中奖记录」随时查看/重看中奖全屏页）。"""
    row = db.by_token((token or "").strip())
    if not row:
        return {"ok": True, "data": {"winner": None}}
    target = env_by_code(row.get("event_code") or "")
    if target is None:
        return {"ok": True, "data": {"winner": None}}
    winner = db.revealed_winner_for_participant(target.event_code, row["id"])
    return {"ok": True, "data": {"winner": me_winner_payload(winner) if winner else None}}


@app.post("/api/control/signin")
async def control_signin(body: ManualSigninIn):
    env = active_env()
    employee = db.get_employee(body.employeeId.strip())
    if not employee:
        raise HTTPException(status_code=404, detail="名单里没有这个人")

    device_id = f"manual-{employee['id']}"
    avatar_key = AVATARS[sum(ord(ch) for ch in employee["id"]) % len(AVATARS)]["key"]
    row, created, error = db.signin_employee(
        env.event_code, employee, avatar_key, device_id
    )
    if error == "device_taken" or row is None:
        raise HTTPException(status_code=409, detail="补签冲突，请重试")

    public = db.public(row)
    if created:
        await env.hub.broadcast({"type": "signin.new", "data": public}, role="screen")
        await env.hub.broadcast(
            {"type": "signin.count", "data": {"count": db.count(env.event_code)}}
        )
    return {
        "ok": True,
        "data": {"participant": public, "existing": not created},
    }


@app.post("/api/control/signin_all")
async def control_signin_all():
    """把员工名单全部补签进当前模式的沙盒（测试彩排时可一键把测试名单填满，不影响另一模式）。"""
    env = active_env()
    created_rows = []
    for listed in db.list_employees():
        employee = db.get_employee(listed["id"])
        if not employee:
            continue
        device_id = f"manual-{employee['id']}"
        avatar_key = AVATARS[sum(ord(ch) for ch in employee["id"]) % len(AVATARS)]["key"]
        row, created, error = db.signin_employee(
            env.event_code, employee, avatar_key, device_id
        )
        if created and row is not None:
            created_rows.append(db.public(row))
    if created_rows:
        for pub in created_rows:
            await env.hub.broadcast({"type": "signin.new", "data": pub}, role="screen")
        await env.hub.broadcast(
            {"type": "signin.count", "data": {"count": db.count(env.event_code)}}
        )
    return {
        "ok": True,
        "data": {"added": len(created_rows), "total": db.count(env.event_code)},
    }


@app.post("/api/control/clear")
async def control_clear():
    env = active_env()
    await env.lottery.reset()
    db.clear(env.event_code)
    _danmaku_last.clear()
    _danmaku_global.clear()
    await env.engine.reset()
    env.stage = "warmup"
    await env.hub.broadcast({"type": "stage.changed", "data": {"stage": "warmup"}})
    await env.hub.broadcast({"type": "signin.reset", "data": {}})
    await env.hub.broadcast({"type": "signin.count", "data": {"count": 0}})
    await env.hub.broadcast({"type": "danmaku.reset", "data": {}}, role="screen")
    return {"ok": True}


# ---------- websocket ----------

@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket, role: str = "h5", token: Optional[str] = None):
    if role not in ("screen", "h5"):
        await websocket.accept()
        await websocket.close(code=4400)
        return

    pid = None
    participant = None
    if role == "screen":
        env = active_env()
    else:
        row = db.by_token(token or "")
        if not row:
            await websocket.accept()
            await websocket.close(code=4401)
            return
        env = env_by_code(row.get("event_code") or "") or active_env()
        pid = row["id"]
        participant = db.public(row)

    hub = env.hub
    engine = env.engine
    lottery = env.lottery
    await hub.connect(websocket, role, pid)
    hello = {
        "role": role,
        "config": config_payload(env),
        "participant": participant,
        "systemMode": env.mode,
    }
    if role == "screen":
        hello["lottery"] = lottery.snapshot()
    else:
        hello["lottery"] = lottery.hello_payload()
    await hub.send(websocket, {"type": "hello", "data": hello})
    if pid is not None:
        await hub.send(websocket, engine.me_payload(pid))
        # 中奖时手机没开着页面：重新打开 H5 连上后补推一次本人已揭晓未展示的中奖全屏页
        pending_winner = lottery.pending_phone_winner(pid)
        if pending_winner:
            await hub.send(websocket, {"type": "lottery.meWinner", "data": pending_winner})

    try:
        while True:
            message = await websocket.receive_json()
            if not isinstance(message, dict):
                continue
            kind = message.get("type")
            if kind == "ping":
                await hub.send(websocket, {"type": "pong", "ts": int(time.time() * 1000)})
            elif kind == "tap":
                engine.tap(pid, message.get("data") or {})
            elif kind == "charge" and pid is not None:
                data = message.get("data") or {}
                await lottery.tap(pid, data.get("n", 1))
            elif kind == "lottery.cheer" and pid is not None and participant is not None:
                data = message.get("data") or {}
                await lottery.relay_cheer(participant, str(data.get("text") or ""))
            elif kind == "lottery.letter" and role == "screen":
                await hub.broadcast(
                    {"type": "lottery.letter", "data": message.get("data") or {}},
                    role="h5",
                )
            elif kind == "lottery.leap" and role == "screen":
                await lottery.leap()
    except WebSocketDisconnect:
        pass
    except Exception:
        pass
    finally:
        hub.disconnect(websocket)
