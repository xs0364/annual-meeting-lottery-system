import json
import secrets
import sqlite3
import threading
from datetime import datetime, timezone

from .config import DATA_DIR, DB_PATH, EVENT_CODE

_lock = threading.Lock()
_init_done = False


def _connect() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH, check_same_thread=False, timeout=5)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    return conn


def init_db() -> None:
    global _init_done
    if _init_done:
        return
    with _lock:
        conn = _connect()
        try:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS participants (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    event_code TEXT NOT NULL,
                    nickname TEXT NOT NULL,
                    dept TEXT NOT NULL DEFAULT '',
                    avatar_key TEXT NOT NULL,
                    device_id TEXT NOT NULL,
                    code TEXT NOT NULL DEFAULT '',
                    token TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    UNIQUE(event_code, device_id),
                    UNIQUE(token)
                );
                CREATE UNIQUE INDEX IF NOT EXISTS idx_participants_code
                    ON participants(event_code, code);

                CREATE TABLE IF NOT EXISTS danmaku (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    event_code TEXT NOT NULL,
                    participant_id INTEGER NOT NULL,
                    content TEXT NOT NULL,
                    created_at TEXT NOT NULL
                );
                CREATE INDEX IF NOT EXISTS idx_danmaku_event
                    ON danmaku(event_code, id);

                CREATE TABLE IF NOT EXISTS employees (
                    id TEXT PRIMARY KEY,
                    cn TEXT NOT NULL,
                    en TEXT NOT NULL,
                    dept TEXT NOT NULL,
                    group_name TEXT NOT NULL DEFAULT '',
                    org_dept TEXT NOT NULL DEFAULT '',
                    office TEXT NOT NULL DEFAULT '',
                    title TEXT NOT NULL DEFAULT '',
                    sort_order INTEGER NOT NULL DEFAULT 0,
                    lottery_name TEXT NOT NULL DEFAULT ''
                );

                CREATE TABLE IF NOT EXISTS lottery_winners (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    event_code TEXT NOT NULL,
                    prize_key TEXT NOT NULL,
                    participant_id INTEGER NOT NULL,
                    employee_id TEXT NOT NULL DEFAULT '',
                    nickname TEXT NOT NULL,
                    english_name TEXT NOT NULL DEFAULT '',
                    lottery_name TEXT NOT NULL DEFAULT '',
                    dept TEXT NOT NULL DEFAULT '',
                    avatar_key TEXT NOT NULL DEFAULT '',
                    order_no INTEGER NOT NULL DEFAULT 0,
                    item TEXT NOT NULL DEFAULT '',
                    created_at TEXT NOT NULL,
                    UNIQUE(event_code, participant_id)
                );
                CREATE INDEX IF NOT EXISTS idx_lottery_winners_event
                    ON lottery_winners(event_code, prize_key);
                """
            )

            cols = {row["name"] for row in conn.execute("PRAGMA table_info(participants)")}
            for name, ddl in (
                ("employee_id", "TEXT"),
                ("english_name", "TEXT NOT NULL DEFAULT ''"),
                ("group_name", "TEXT NOT NULL DEFAULT ''"),
                ("lottery_name", "TEXT NOT NULL DEFAULT ''"),
            ):
                if name not in cols:
                    conn.execute(f"ALTER TABLE participants ADD COLUMN {name} {ddl}")

            lw_cols = {row["name"] for row in conn.execute("PRAGMA table_info(lottery_winners)")}
            if "item" not in lw_cols:
                conn.execute(
                    "ALTER TABLE lottery_winners ADD COLUMN item TEXT NOT NULL DEFAULT ''"
                )
            if "revealed_at" not in lw_cols:
                conn.execute("ALTER TABLE lottery_winners ADD COLUMN revealed_at TEXT")
            if "phone_ack_at" not in lw_cols:
                conn.execute("ALTER TABLE lottery_winners ADD COLUMN phone_ack_at TEXT")

            emp_cols = {row["name"] for row in conn.execute("PRAGMA table_info(employees)")}
            if "lottery_name" not in emp_cols:
                conn.execute(
                    "ALTER TABLE employees ADD COLUMN lottery_name TEXT NOT NULL DEFAULT ''"
                )

            conn.execute(
                """CREATE UNIQUE INDEX IF NOT EXISTS idx_participants_employee
                   ON participants(event_code, employee_id)
                   WHERE employee_id IS NOT NULL"""
            )
            conn.commit()
        finally:
            conn.close()

    seed_employees()
    _init_done = True


def seed_employees() -> int:
    """Replace the employee roster from data/employees.json (generated by scripts/import_roster.py)."""
    path = DATA_DIR / "employees.json"
    if not path.exists():
        return 0
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        print(f"employee seed skipped: {exc}")
        return 0

    with _lock:
        conn = _connect()
        try:
            conn.execute("DELETE FROM employees")
            conn.executemany(
                """INSERT INTO employees
                   (id, cn, en, dept, group_name, org_dept, office, title, sort_order, lottery_name)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                [
                    (
                        e["id"],
                        e["cn"],
                        e["en"],
                        e["dept"],
                        e.get("group", ""),
                        e.get("orgDept", ""),
                        e.get("office", ""),
                        e.get("title", ""),
                        i,
                        e.get("lotteryName", ""),
                    )
                    for i, e in enumerate(data)
                ],
            )
            conn.commit()
            return len(data)
        finally:
            conn.close()


def get_employee(employee_id: str):
    with _lock:
        conn = _connect()
        try:
            row = conn.execute(
                "SELECT * FROM employees WHERE id=?", (employee_id,)
            ).fetchone()
            return dict(row) if row else None
        finally:
            conn.close()


def list_employees():
    with _lock:
        conn = _connect()
        try:
            rows = conn.execute(
                """SELECT id, cn, en, dept, group_name, office, title, lottery_name
                   FROM employees ORDER BY sort_order"""
            ).fetchall()
            return [
                {
                    "id": r["id"],
                    "cn": r["cn"],
                    "en": r["en"],
                    "dept": r["dept"],
                    "group": r["group_name"],
                    "office": r["office"],
                    "title": r["title"],
                    "lotteryName": r["lottery_name"],
                }
                for r in rows
            ]
        finally:
            conn.close()


def signin_employee(event_code: str, employee: dict, avatar_key: str, device_id: str):
    """Return (row_dict, created, error). One employee can sign in once per event."""
    token = secrets.token_urlsafe(24)
    now = datetime.now(timezone.utc).isoformat(timespec="seconds")
    with _lock:
        conn = _connect()
        try:
            existing = conn.execute(
                "SELECT * FROM participants WHERE event_code=? AND employee_id=?",
                (event_code, employee["id"]),
            ).fetchone()
            if existing:
                return dict(existing), False, ""

            device_row = conn.execute(
                "SELECT * FROM participants WHERE event_code=? AND device_id=?",
                (event_code, device_id),
            ).fetchone()
            if device_row:
                return None, False, "device_taken"

            cur = conn.execute(
                """INSERT INTO participants
                   (event_code, nickname, dept, avatar_key, device_id, code, token, created_at,
                    employee_id, english_name, group_name, lottery_name)
                   VALUES (?, ?, ?, ?, ?, '', ?, ?, ?, ?, ?, ?)""",
                (
                    event_code,
                    employee["cn"],
                    employee["dept"],
                    avatar_key,
                    device_id,
                    token,
                    now,
                    employee["id"],
                    employee["en"],
                    employee["group_name"],
                    employee["lottery_name"],
                ),
            )
            pid = cur.lastrowid
            code = f"A-{pid:03d}"
            conn.execute("UPDATE participants SET code=? WHERE id=?", (code, pid))
            conn.commit()
            row = conn.execute("SELECT * FROM participants WHERE id=?", (pid,)).fetchone()
            return dict(row), True, ""
        except sqlite3.IntegrityError:
            conn.rollback()
            existing = conn.execute(
                "SELECT * FROM participants WHERE event_code=? AND employee_id=?",
                (event_code, employee["id"]),
            ).fetchone()
            if existing:
                return dict(existing), False, ""
            return None, False, "device_taken"
        finally:
            conn.close()


def by_token(token: str):
    with _lock:
        conn = _connect()
        try:
            row = conn.execute(
                "SELECT * FROM participants WHERE token=?", (token,)
            ).fetchone()
            return dict(row) if row else None
        finally:
            conn.close()


def list_participants(event_code: str = EVENT_CODE):
    with _lock:
        conn = _connect()
        try:
            rows = conn.execute(
                "SELECT * FROM participants WHERE event_code=? ORDER BY id ASC",
                (event_code,),
            ).fetchall()
            return [dict(r) for r in rows]
        finally:
            conn.close()


def count(event_code: str = EVENT_CODE) -> int:
    with _lock:
        conn = _connect()
        try:
            row = conn.execute(
                "SELECT COUNT(*) AS n FROM participants WHERE event_code=?",
                (event_code,),
            ).fetchone()
            return int(row["n"])
        finally:
            conn.close()


def add_danmaku(event_code: str, participant_id: int, content: str) -> dict:
    now = datetime.now(timezone.utc).isoformat(timespec="seconds")
    with _lock:
        conn = _connect()
        try:
            cur = conn.execute(
                """INSERT INTO danmaku (event_code, participant_id, content, created_at)
                   VALUES (?, ?, ?, ?)""",
                (event_code, participant_id, content, now),
            )
            conn.commit()
            row = conn.execute(
                "SELECT * FROM danmaku WHERE id=?", (cur.lastrowid,)
            ).fetchone()
            return dict(row)
        finally:
            conn.close()


def add_lottery_winners(event_code: str, prize_key: str, winners: list[dict]) -> int:
    now = datetime.now(timezone.utc).isoformat(timespec="seconds")
    with _lock:
        conn = _connect()
        try:
            row = conn.execute(
                "SELECT COUNT(*) AS n FROM lottery_winners WHERE event_code=? AND prize_key=?",
                (event_code, prize_key),
            ).fetchone()
            base = int(row["n"]) if row else 0
            for index, p in enumerate(winners, 1):
                conn.execute(
                    """INSERT OR IGNORE INTO lottery_winners
                       (event_code, prize_key, participant_id, employee_id, nickname,
                        english_name, lottery_name, dept, avatar_key, order_no, item, created_at)
                       VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                    (
                        event_code,
                        prize_key,
                        p["id"],
                        p.get("employee_id") or "",
                        p["nickname"],
                        p.get("english_name") or "",
                        p.get("lottery_name") or "",
                        p.get("dept") or "",
                        p.get("avatar_key") or "",
                        base + index,
                        p.get("item") or "",
                        now,
                    ),
                )
            conn.commit()
            return len(winners)
        finally:
            conn.close()


def list_lottery_winners(event_code: str = EVENT_CODE) -> list[dict]:
    with _lock:
        conn = _connect()
        try:
            rows = conn.execute(
                """SELECT * FROM lottery_winners WHERE event_code=?
                   ORDER BY id ASC""",
                (event_code,),
            ).fetchall()
            return [dict(r) for r in rows]
        finally:
            conn.close()


def mark_lottery_revealed(
    event_code: str, prize_key: str, participant_ids: list[int] | None = None
) -> list[dict]:
    """把奖项中奖记录标记为「已在大屏揭晓」，返回本次新标记的记录（用于推送手机端）。"""
    now = datetime.now(timezone.utc).isoformat(timespec="seconds")
    with _lock:
        conn = _connect()
        try:
            if participant_ids is None:
                rows = conn.execute(
                    """SELECT * FROM lottery_winners
                       WHERE event_code=? AND prize_key=? AND revealed_at IS NULL
                       ORDER BY order_no ASC, id ASC""",
                    (event_code, prize_key),
                ).fetchall()
            else:
                ids = [int(x) for x in participant_ids]
                if not ids:
                    return []
                marks = ",".join("?" for _ in ids)
                rows = conn.execute(
                    f"""SELECT * FROM lottery_winners
                        WHERE event_code=? AND prize_key=? AND revealed_at IS NULL
                          AND participant_id IN ({marks})
                        ORDER BY order_no ASC, id ASC""",
                    (event_code, prize_key, *ids),
                ).fetchall()
            for r in rows:
                conn.execute(
                    "UPDATE lottery_winners SET revealed_at=? WHERE id=?",
                    (now, r["id"]),
                )
            conn.commit()
            return [dict(r) for r in rows]
        finally:
            conn.close()


def unacked_revealed_winner(event_code: str, participant_id: int) -> dict | None:
    """该参与者已揭晓但手机端还没展示过（未确认）的中奖记录。"""
    with _lock:
        conn = _connect()
        try:
            row = conn.execute(
                """SELECT * FROM lottery_winners
                   WHERE event_code=? AND participant_id=?
                     AND revealed_at IS NOT NULL AND phone_ack_at IS NULL
                   ORDER BY id DESC LIMIT 1""",
                (event_code, participant_id),
            ).fetchone()
            return dict(row) if row else None
        finally:
            conn.close()


def ack_phone_winner(event_code: str, participant_id: int) -> None:
    """手机端已全屏展示过一次中奖页，之后不再重复推送/补弹。"""
    now = datetime.now(timezone.utc).isoformat(timespec="seconds")
    with _lock:
        conn = _connect()
        try:
            conn.execute(
                """UPDATE lottery_winners SET phone_ack_at=?
                   WHERE event_code=? AND participant_id=?
                     AND revealed_at IS NOT NULL AND phone_ack_at IS NULL""",
                (now, event_code, participant_id),
            )
            conn.commit()
        finally:
            conn.close()


def revealed_winner_for_participant(event_code: str, participant_id: int) -> dict | None:
    """本人已在大屏揭晓的中奖记录（供 H5「我的中奖记录」随时重看）。"""
    with _lock:
        conn = _connect()
        try:
            row = conn.execute(
                """SELECT * FROM lottery_winners
                   WHERE event_code=? AND participant_id=? AND revealed_at IS NOT NULL
                   ORDER BY id DESC LIMIT 1""",
                (event_code, participant_id),
            ).fetchone()
            return dict(row) if row else None
        finally:
            conn.close()


def set_lottery_items(event_code: str, prize_key: str, pairs: list[tuple[int, str]]) -> None:
    with _lock:
        conn = _connect()
        try:
            for participant_id, item in pairs:
                conn.execute(
                    """UPDATE lottery_winners SET item=?
                       WHERE event_code=? AND prize_key=? AND participant_id=?""",
                    (item, event_code, prize_key, participant_id),
                )
            conn.commit()
        finally:
            conn.close()


def clear_lottery(event_code: str = EVENT_CODE) -> None:
    with _lock:
        conn = _connect()
        try:
            conn.execute(
                "DELETE FROM lottery_winners WHERE event_code=?", (event_code,)
            )
            conn.execute(
                "DELETE FROM sqlite_sequence WHERE name='lottery_winners'"
            )
            conn.commit()
        finally:
            conn.close()


def clear(event_code: str = EVENT_CODE) -> None:
    with _lock:
        conn = _connect()
        try:
            conn.execute("DELETE FROM participants WHERE event_code=?", (event_code,))
            conn.execute("DELETE FROM danmaku WHERE event_code=?", (event_code,))
            conn.execute(
                "DELETE FROM lottery_winners WHERE event_code=?", (event_code,)
            )
            conn.execute(
                "DELETE FROM sqlite_sequence WHERE name IN "
                "('participants', 'danmaku', 'lottery_winners')"
            )
            conn.commit()
        finally:
            conn.close()


def public(row: dict) -> dict:
    return {
        "id": row["id"],
        "code": row["code"],
        "nickname": row["nickname"],
        "dept": row["dept"],
        "avatarKey": row["avatar_key"],
        "employeeId": row.get("employee_id") or "",
        "englishName": row.get("english_name") or "",
        "groupName": row.get("group_name") or "",
        "lotteryName": row.get("lottery_name") or "",
        "createdAt": row["created_at"],
    }
