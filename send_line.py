#!/usr/bin/env python3
"""quotes.csv から今日の1件を選び、LINE Messaging API の push で送る。

使い方:
  python3 send_line.py --dry-run             # 送らずに内容と選定理由を表示(CSVも更新しない)
  python3 send_line.py                       # 本番送信。成功したら sent_date を更新し logs/ に記録
  python3 send_line.py --dry-run --date 2026-12-26   # 日付を指定して選定を確認

.env(またはプロセスの環境変数)に LINE_CHANNEL_ACCESS_TOKEN / LINE_USER_ID を置く。
トークンの値は画面にもログにも出さない。
"""
from __future__ import annotations

import argparse
import calendar
import csv
import datetime as dt
import json
import os
import sys
import uuid
from pathlib import Path
from zoneinfo import ZoneInfo

import requests

ROOT = Path(__file__).resolve().parent
QUOTES = ROOT / "quotes.csv"
LOG_DIR = ROOT / "logs"
ENV_FILE = ROOT / ".env"
TZ = ZoneInfo("Asia/Tokyo")
ENDPOINT = "https://api.line.me/v2/bot/message/push"
MAX_CHARS = 400  # 読みやすさの目安(超えたら警告のみ)

FIELDS = ["id", "slot", "scene", "quote", "person", "role", "source", "source_url",
          "confidence", "background", "next_action", "rephrase", "score", "score_note",
          "status", "sent_date"]

# 曜日(0=月)→ (slot, 優先scene のリスト)
WEEKDAY_PLAN = {
    0: ("business", ["商談準備"]),
    1: ("business", ["顧客との信頼"]),
    2: ("business", ["数字・パイプライン"]),
    3: ("business", ["失注・停滞", "意思決定・危機対応"]),
    4: ("business", ["クロージング"]),
    5: ("lifelesson", ["締めの一言"]),
    6: ("business", ["チーム運営・育成"]),
}


def plan_for(day: dt.date) -> tuple[str, list[str], str]:
    """今日の slot・優先scene・理由を返す(暦による上書きを含む)。"""
    wd = day.weekday()
    slot, scenes = WEEKDAY_PLAN[wd]
    reason = "曜日の基本割り当て"
    if slot != "business":
        return slot, scenes, reason

    last_day = calendar.monthrange(day.year, day.month)[1]
    in_last_week = day.day > last_day - 7
    in_first_week = day.day <= 7

    # 12月は下旬に動きが鈍るため、上中旬(〜20日)の水・木で刈り取りを前倒し
    if day.month == 12 and day.day <= 20 and wd in (2, 3):
        return slot, ["クロージング"] + scenes, "12月上中旬:下旬の失速前に刈り取り"
    # 年度末(3月)の後半は水・木もクロージング寄り
    if day.month == 3 and day.day >= 15 and wd in (2, 3):
        return slot, ["クロージング"] + scenes, "年度末:クロージング優先"
    if in_last_week and wd in (2, 3):
        return slot, ["クロージング"] + scenes, "月末最終週:クロージング優先"
    if in_first_week and wd in (0, 1):
        return slot, ["商談準備"] + [s for s in scenes if s != "商談準備"], "月初第1週:商談準備・計画優先"
    return slot, scenes, reason


def load_env() -> None:
    if not ENV_FILE.exists():
        return
    for line in ENV_FILE.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))


def read_rows() -> list[dict]:
    with QUOTES.open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def write_rows(rows: list[dict]) -> None:
    tmp = QUOTES.with_suffix(".csv.tmp")
    with tmp.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS)
        w.writeheader()
        for r in rows:
            w.writerow({k: r.get(k, "") for k in FIELDS})
    tmp.replace(QUOTES)


def last_sent_person(rows: list[dict]) -> str:
    sent = [r for r in rows if r.get("sent_date")]
    if not sent:
        return ""
    return max(sent, key=lambda r: r["sent_date"])["person"]


def pick(rows: list[dict], slot: str, scenes: list[str]) -> tuple[dict | None, str]:
    pool = [r for r in rows if r["status"] == "approved" and not r["sent_date"] and r["slot"] == slot
            and (slot != "business" or r["confidence"] in ("A", "B"))]
    if not pool:
        return None, f"{slot} 枠の未送信在庫がありません"
    prev = last_sent_person(rows)

    def best(cands: list[dict]) -> dict | None:
        if not cands:
            return None
        # 前日と同じ人物は避け、確度の高いもの→スコアの高いもの→id順
        cands = sorted(cands, key=lambda r: (r["person"] == prev, r["confidence"],
                                             -float(r["score"] or 0), r["id"]))
        return cands[0]

    for sc in scenes:
        r = best([r for r in pool if r["scene"] == sc])
        if r:
            return r, f"優先scene「{sc}」から選定"
    return best(pool), f"優先scene({'/'.join(scenes)})の在庫切れのため、他のsceneから選定"


def format_message(r: dict) -> str:
    if r["slot"] == "lifelesson":
        lines = ["【今週の締めの一言】", f"「{r['quote']}」({r['person']})",
                 f"背景:{r['background']}", f"話のタネ:{r['next_action']}"]
        if r["confidence"] == "C" and "と伝わる" not in r["background"]:
            lines[1] += "と伝わる"
    else:
        lines = [f"【{r['scene']}】", f"「{r['quote']}」({r['person']})",
                 f"背景:{r['background']}", f"今日の一手:{r['next_action']}",
                 f"部下への伝え方:{r['rephrase']}"]
        if r["confidence"] == "C":
            lines.append("※出典は伝承です")
    return "\n".join(lines)


def log(entry: dict) -> None:
    LOG_DIR.mkdir(exist_ok=True)
    path = LOG_DIR / f"{entry['date'][:7]}.jsonl"
    with path.open("a", encoding="utf-8") as f:
        f.write(json.dumps(entry, ensure_ascii=False) + "\n")


def push(text: str) -> requests.Response:
    token = os.environ.get("LINE_CHANNEL_ACCESS_TOKEN", "")
    to = os.environ.get("LINE_USER_ID", "")
    if not to:
        raise SystemExit("LINE_USER_ID が設定されていません(.env を確認)")
    if not token:
        # クラウド環境では、ネットワークのプロキシが Authorization ヘッダーに本物のトークンを差し込む。
        # ローカルで .env が無い場合は、ここで送ると 401 になる。
        token = "proxy-injected"
    return requests.post(
        ENDPOINT,
        headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json",
                 "X-Line-Retry-Key": str(uuid.uuid4())},
        json={"to": to, "messages": [{"type": "text", "text": text}]},
        timeout=20,
    )


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true", help="送信せず内容を表示する")
    ap.add_argument("--date", help="YYYY-MM-DD(既定は今日・Asia/Tokyo)")
    args = ap.parse_args()

    day = dt.date.fromisoformat(args.date) if args.date else dt.datetime.now(TZ).date()
    slot, scenes, plan_reason = plan_for(day)
    rows = read_rows()
    if not args.dry_run and any(r.get("sent_date") == day.isoformat() for r in rows):
        print(f"[SKIP] {day.isoformat()} は送信済みです。二重送信しません。")
        return 0
    row, pick_reason = pick(rows, slot, scenes)
    head = f"{day.isoformat()}({'月火水木金土日'[day.weekday()]}) slot={slot} 優先={'/'.join(scenes)} [{plan_reason}]"

    if row is None:
        print(f"[ERROR] {head}: {pick_reason}。送信しません。", file=sys.stderr)
        if not args.dry_run:
            log({"date": day.isoformat(), "result": "no_stock", "slot": slot, "scenes": scenes})
        return 2

    text = format_message(row)
    print(head)
    print(f"選定: id={row['id']} / {pick_reason}")
    print(f"文字数: {len(text)}" + ("  ※400字超" if len(text) > MAX_CHARS else ""))
    print("-" * 40)
    print(text)
    print("-" * 40)

    if args.dry_run:
        print("[dry-run] 送信していません。CSVも更新していません。")
        return 0

    load_env()
    resp = push(text)
    ok = resp.status_code == 200
    log({"date": day.isoformat(), "result": "sent" if ok else "error", "id": row["id"],
         "status_code": resp.status_code, "response": resp.text[:300] if not ok else ""})
    if not ok:
        print(f"[ERROR] LINE API {resp.status_code}: {resp.text[:300]}", file=sys.stderr)
        return 1
    for r in rows:
        if r["id"] == row["id"]:
            r["sent_date"] = day.isoformat()
    write_rows(rows)
    print(f"送信しました(id={row['id']})。sent_date を更新しました。")
    return 0


if __name__ == "__main__":
    sys.exit(main())
