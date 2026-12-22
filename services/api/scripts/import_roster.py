"""Import an employee roster (.xls) into data/employees.json.

Usage:
    services/api/.venv/Scripts/python services/api/scripts/import_roster.py "path/to/roster.xls"

Only name/department/office/title fields are kept; email and phone are dropped.
"""
import argparse
import json
import re
import sys
from collections import Counter
from pathlib import Path

import xlrd

BASE_DIR = Path(__file__).resolve().parent.parent
OUT_PATH = BASE_DIR / "data" / "employees.json"
sys.path.insert(0, str(BASE_DIR))

from app.config import lottery_name  # noqa: E402

EVENT_DEPTS = ["行政部", "财务部", "运营部", "市场部", "操作部", "销售部", "技术部"]


def slugify(name: str, used: set[str]) -> str:
    base = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-") or "employee"
    slug = base
    index = 2
    while slug in used:
        slug = f"{base}-{index}"
        index += 1
    used.add(slug)
    return slug


def event_dept(org: str, group: str) -> str:
    return org or group


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("xls", help="path to the in-service employee .xls export")
    args = parser.parse_args()

    sheet = xlrd.open_workbook(args.xls).sheet_by_index(0)
    rows: list[dict] = []
    used: set[str] = set()

    for r in range(1, sheet.nrows):
        values = [str(sheet.cell_value(r, c)).strip() for c in range(sheet.ncols)]
        values += [""] * (9 - len(values))
        office, org, group, title, en, cn, _email, _phone, _note = values[:9]
        if not en or not cn:
            continue
        rows.append(
            {
                "id": slugify(en, used),
                "cn": cn,
                "en": en,
                "dept": event_dept(org, group),
                "group": group,
                "orgDept": org,
                "office": office,
                "title": title,
                "lotteryName": lottery_name(en),
            }
        )

    rows.sort(
        key=lambda e: (
            EVENT_DEPTS.index(e["dept"]) if e["dept"] in EVENT_DEPTS else 99,
            e["en"].lower(),
        )
    )

    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    OUT_PATH.write_text(
        json.dumps(rows, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )

    print(f"wrote {len(rows)} employees -> {OUT_PATH}")
    print("dept:", Counter(e["dept"] for e in rows).most_common())
    print("group:", Counter(e["group"] for e in rows).most_common())


if __name__ == "__main__":
    main()
