"""Local, account-scoped-by-file farmer log. Input JSON is never sent anywhere."""
import argparse
from contextlib import contextmanager
from datetime import datetime, timezone
import json
import math
import os
from pathlib import Path
import re
import sqlite3
import stat
import sys

SCHEMA = """
CREATE TABLE IF NOT EXISTS fields (
    field_id TEXT PRIMARY KEY, lon REAL NOT NULL, lat REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS events (
    field_id TEXT NOT NULL REFERENCES fields(field_id),
    event_id TEXT NOT NULL, occurred_at TEXT NOT NULL,
    kind TEXT NOT NULL, details TEXT NOT NULL,
    PRIMARY KEY (field_id, event_id)
);
CREATE INDEX IF NOT EXISTS events_time ON events(field_id, occurred_at DESC, event_id);
"""
KINDS = {
    "crop": ({"crop"}, {"variety", "stage"}),
    "watering": ({"quantity", "unit"}, {"method"}),
    "fertilizer": ({"product", "quantity", "unit"}, {"method"}),
    "harvest": ({"crop", "quantity", "unit"}, {"note"}),
    "pest": ({"observed_label"}, {"note"}),
}
UNITS = {
    "watering": {"L", "m3", "mm"},
    "fertilizer": {"g", "kg", "t", "mL", "L"},
    "harvest": {"g", "kg", "t", "count"},
}
MAX_JSON = 64_000


def identifier(value):
    if not isinstance(value, str) or not re.fullmatch(r"[A-Za-z0-9_-]{1,80}", value):
        raise ValueError("IDs must be 1–80 letters, digits, underscores or hyphens")
    return value


def text_field(value, limit=200):
    if not isinstance(value, str) or not 1 <= len(value.strip()) <= limit or any(ord(c) < 32 for c in value):
        raise ValueError("Invalid text field")
    return value.strip()


def finite(value):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        raise ValueError("Expected a finite numeric value")
    return float(value)


def location(lon, lat):
    lon, lat = finite(lon), finite(lat)
    if not (-180 <= lon <= 180 and -90 <= lat <= 90):
        raise ValueError("Coordinates out of range")
    return lon, lat


def timestamp(value):
    if not isinstance(value, str):
        raise ValueError("Expected an ISO 8601 timestamp including a timezone")
    t = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if t.tzinfo is None:
        raise ValueError("Timestamp requires timezone")
    return t.astimezone(timezone.utc).isoformat(timespec="microseconds")


def clean_event(event):
    if not isinstance(event, dict) or set(event) != {"field_id", "event_id", "occurred_at", "kind", "details"}:
        raise ValueError("Event requires field_id, event_id, occurred_at, kind and details")
    kind = event["kind"]
    if not isinstance(kind, str) or kind not in KINDS:
        raise ValueError("Unknown farmer event kind")
    required, optional = KINDS[kind]
    details = event["details"]
    if not isinstance(details, dict) or not required <= details.keys() <= required | optional:
        raise ValueError("Invalid detail keys for this event kind")
    clean = {}
    for key, value in details.items():
        if key == "quantity":
            clean[key] = finite(value)
            if not 0 < clean[key] <= 1_000_000_000:
                raise ValueError("Quantity must be positive and at most one billion")
        elif key == "unit":
            clean[key] = text_field(value)
            if clean[key] not in UNITS[kind]:
                raise ValueError("Unsupported unit for event kind")
        else:
            clean[key] = text_field(value)
    occurred = timestamp(event["occurred_at"])
    if datetime.fromisoformat(occurred) > datetime.now(timezone.utc):
        raise ValueError("Occurred-at time cannot be in the future")
    return identifier(event["field_id"]), identifier(event["event_id"]), occurred, kind, clean


@contextmanager
def database(path, write=False):
    p = Path(path)
    if write:
        try:
            fd = os.open(p, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        except FileExistsError:
            pass
        else:
            os.close(fd)
    st = p.lstat()
    if not stat.S_ISREG(st.st_mode) or (os.name == "posix" and st.st_mode & 0o077):
        raise ValueError("Farmer database must be a regular private file (chmod 600)")
    db = sqlite3.connect(p.resolve().as_uri() + ("?mode=rw" if write else "?mode=ro"), uri=True)
    db.row_factory = sqlite3.Row
    try:
        db.execute("PRAGMA foreign_keys=ON")
        if write:
            db.executescript(SCHEMA)
        with db:
            yield db
    finally:
        db.close()


def register(path, field_id, lon, lat):
    field_id = identifier(field_id)
    lon, lat = location(lon, lat)
    with database(path, write=True) as db:
        db.execute("INSERT INTO fields VALUES (?,?,?) ON CONFLICT(field_id) DO NOTHING", (field_id, lon, lat))
        row = db.execute("SELECT lon,lat FROM fields WHERE field_id=?", (field_id,)).fetchone()
        if (row["lon"], row["lat"]) != (lon, lat):
            raise ValueError("A field ID is already registered with different coordinates")
    return {"field_id": field_id, "status": "registered"}


def append(path, event):
    field_id, event_id, occurred, kind, details = clean_event(event)
    payload = json.dumps(details, sort_keys=True, separators=(",", ":"))
    with database(path, write=True) as db:
        if not db.execute("SELECT 1 FROM fields WHERE field_id=?", (field_id,)).fetchone():
            raise ValueError("Register the field before logging events")
        count = db.execute("INSERT INTO events VALUES (?,?,?,?,?) ON CONFLICT(field_id,event_id) DO NOTHING",
                           (field_id, event_id, occurred, kind, payload)).rowcount
        if not count:
            existing = db.execute("SELECT occurred_at,kind,details FROM events WHERE field_id=? AND event_id=?",
                                  (field_id, event_id)).fetchone()
            if tuple(existing) != (occurred, kind, payload):
                raise ValueError("Event ID already exists with a different payload")
    return {"field_id": field_id, "event_id": event_id, "status": "recorded" if count else "already_recorded"}


def read(path, field_id, end_exclusive=None, limit=200):
    field_id = identifier(field_id)
    if isinstance(limit, bool) or not isinstance(limit, int) or not 1 <= limit <= 1000:
        raise ValueError("Limit must be 1–1000")
    cutoff = timestamp(end_exclusive) if end_exclusive else "9999-12-31"
    with database(path) as db:
        field = db.execute("SELECT lon,lat FROM fields WHERE field_id=?", (field_id,)).fetchone()
        if field is None:
            return None, [], False
        rows = db.execute("""SELECT event_id,kind,occurred_at,details FROM events
                          WHERE field_id=? AND occurred_at<? ORDER BY occurred_at DESC, event_id LIMIT ?""",
                          (field_id, cutoff, limit+1)).fetchall()
    return (field["lon"], field["lat"]), [
        {**dict(r), "details": json.loads(r["details"])} for r in rows[:limit]
    ], len(rows) > limit


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--db", type=Path, required=True)
    sub = p.add_subparsers(dest="command", required=True)
    field = sub.add_parser("register-field")
    field.add_argument("field_id")
    field.add_argument("--lat", required=True, type=float)
    field.add_argument("--lon", required=True, type=float)
    sub.add_parser("append", help="Read the event JSON from stdin")
    events = sub.add_parser("list")
    events.add_argument("field_id")
    events.add_argument("--limit", type=int, default=200)
    opts = p.parse_args(argv)
    try:
        if opts.command == "register-field":
            result = register(opts.db, opts.field_id, opts.lon, opts.lat)
        elif opts.command == "append":
            raw = sys.stdin.read(MAX_JSON + 1)
            if len(raw) > MAX_JSON:
                raise ValueError("Event JSON exceeds size limit")
            result = append(opts.db, json.loads(raw))
        else:
            found, records, more = read(opts.db, opts.field_id, limit=opts.limit)
            if not found:
                raise ValueError("Field not found")
            result = {"field_id": opts.field_id, "events": records, "truncated": more}
    except (ValueError, OverflowError, OSError, sqlite3.Error) as e:
        p.exit(2, f"farmer_log: {type(e).__name__}: {e}\n")
    print(json.dumps(result, ensure_ascii=False, allow_nan=False))


if __name__ == "__main__":
    main()
