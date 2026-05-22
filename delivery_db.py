"""
delivery_db.py — SQLite-based delivery management for SightWatch
Handles resident registry and package tracking
"""

import sqlite3
from pathlib import Path
from datetime import datetime

DB_PATH = Path("delivery.db")


def get_conn():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    conn = get_conn()
    c = conn.cursor()

    # Residents table
    c.execute("""
        CREATE TABLE IF NOT EXISTS residents (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            flat_no TEXT NOT NULL,
            name TEXT NOT NULL,
            phone TEXT NOT NULL,
            added TEXT DEFAULT (datetime('now','localtime'))
        )
    """)

    # Packages table
    c.execute("""
        CREATE TABLE IF NOT EXISTS packages (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            tracking_id TEXT NOT NULL UNIQUE,
            flat_no TEXT NOT NULL,
            resident_name TEXT NOT NULL,
            resident_phone TEXT NOT NULL,
            courier TEXT DEFAULT 'Unknown',
            description TEXT DEFAULT '',
            status TEXT DEFAULT 'Pending',
            registered_at TEXT DEFAULT (datetime('now','localtime')),
            delivered_at TEXT
        )
    """)

    # Delivery log table (every scan gets logged)
    c.execute("""
        CREATE TABLE IF NOT EXISTS delivery_log (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            tracking_id TEXT,
            flat_no TEXT,
            resident_name TEXT,
            action TEXT,
            note TEXT,
            scanned_at TEXT DEFAULT (datetime('now','localtime'))
        )
    """)

    conn.commit()
    conn.close()


# ── Residents ────────────────────────────────────────────────────────

def add_resident(flat_no: str, name: str, phone: str) -> tuple[bool, str]:
    try:
        conn = get_conn()
        conn.execute(
            "INSERT INTO residents (flat_no, name, phone) VALUES (?, ?, ?)",
            (flat_no.strip().upper(), name.strip(), phone.strip())
        )
        conn.commit()
        conn.close()
        return True, "Resident added"
    except Exception as e:
        return False, str(e)


def get_all_residents() -> list[dict]:
    conn = get_conn()
    rows = conn.execute("SELECT * FROM residents ORDER BY flat_no").fetchall()
    conn.close()
    return [dict(r) for r in rows]


def get_resident_by_flat(flat_no: str) -> dict | None:
    conn = get_conn()
    row = conn.execute(
        "SELECT * FROM residents WHERE flat_no = ? LIMIT 1",
        (flat_no.strip().upper(),)
    ).fetchone()
    conn.close()
    return dict(row) if row else None


def remove_resident(resident_id: int):
    conn = get_conn()
    conn.execute("DELETE FROM residents WHERE id = ?", (resident_id,))
    conn.commit()
    conn.close()


# ── Packages ─────────────────────────────────────────────────────────

def register_package(tracking_id: str, flat_no: str, courier: str = "Unknown",
                     description: str = "") -> tuple[bool, str]:
    flat_no = flat_no.strip().upper()
    resident = get_resident_by_flat(flat_no)
    if not resident:
        return False, f"No resident found for flat {flat_no}"
    try:
        conn = get_conn()
        conn.execute("""
            INSERT INTO packages (tracking_id, flat_no, resident_name, resident_phone, courier, description)
            VALUES (?, ?, ?, ?, ?, ?)
        """, (tracking_id.strip(), flat_no, resident["name"], resident["phone"], courier, description))
        conn.commit()
        conn.close()
        return True, f"Package registered for {resident['name']} — Flat {flat_no}"
    except sqlite3.IntegrityError:
        return False, f"Tracking ID '{tracking_id}' already registered"
    except Exception as e:
        return False, str(e)


def lookup_package(tracking_id: str) -> dict | None:
    conn = get_conn()
    row = conn.execute(
        "SELECT * FROM packages WHERE tracking_id = ?",
        (tracking_id.strip(),)
    ).fetchone()
    conn.close()
    return dict(row) if row else None


def mark_delivered(tracking_id: str) -> bool:
    conn = get_conn()
    conn.execute("""
        UPDATE packages SET status = 'Delivered', delivered_at = datetime('now','localtime')
        WHERE tracking_id = ?
    """, (tracking_id.strip(),))
    conn.commit()
    conn.close()
    return True


def get_all_packages(status_filter: str = None) -> list[dict]:
    conn = get_conn()
    if status_filter:
        rows = conn.execute(
            "SELECT * FROM packages WHERE status = ? ORDER BY registered_at DESC",
            (status_filter,)
        ).fetchall()
    else:
        rows = conn.execute(
            "SELECT * FROM packages ORDER BY registered_at DESC"
        ).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def get_packages_by_flat(flat_no: str) -> list[dict]:
    conn = get_conn()
    rows = conn.execute(
        "SELECT * FROM packages WHERE flat_no = ? ORDER BY registered_at DESC",
        (flat_no.strip().upper(),)
    ).fetchall()
    conn.close()
    return [dict(r) for r in rows]


# ── Delivery Log ─────────────────────────────────────────────────────

def log_scan(tracking_id: str, flat_no: str, resident_name: str,
             action: str, note: str = ""):
    conn = get_conn()
    conn.execute("""
        INSERT INTO delivery_log (tracking_id, flat_no, resident_name, action, note)
        VALUES (?, ?, ?, ?, ?)
    """, (tracking_id, flat_no, resident_name, action, note))
    conn.commit()
    conn.close()


def get_delivery_log(limit: int = 100) -> list[dict]:
    conn = get_conn()
    rows = conn.execute(
        "SELECT * FROM delivery_log ORDER BY scanned_at DESC LIMIT ?",
        (limit,)
    ).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def count_today_deliveries() -> int:
    conn = get_conn()
    today = datetime.now().strftime("%Y-%m-%d")
    row = conn.execute(
        "SELECT COUNT(*) as c FROM delivery_log WHERE scanned_at LIKE ? AND action = 'delivered'",
        (f"{today}%",)
    ).fetchone()
    conn.close()
    return row["c"] if row else 0


def count_pending_packages() -> int:
    conn = get_conn()
    row = conn.execute(
        "SELECT COUNT(*) as c FROM packages WHERE status = 'Pending'"
    ).fetchone()
    conn.close()
    return row["c"] if row else 0


# Init DB on import
init_db()
