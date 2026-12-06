"""Medifolio — eFolio Medicine: pharmacy inventory API (FastAPI + SQLite).

DB path is read from DB_PATH env on EVERY request (default app.db), never
cached at import time, so tests can point it at a tmp file. Tables are
created on demand and seeded when empty.
Disclaimer: demo only, NOT medical advice. Consult a pharmacist/doctor.
"""
from __future__ import annotations

import os
import sqlite3
from datetime import date, timedelta
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from .ai import DISCLAIMER, check_interactions

app = FastAPI(title="Medifolio — eFolio Medicine",
              description="Pharmacy medicine inventory with a local AI interaction checker. "
                          "Demo only — NOT medical advice. Consult a pharmacist/doctor.",
              version="0.1.0")
LOW_STOCK, REFILL_EXPIRY_DAYS = 10, 30
# name, category, stock, price_bdt, expiry_date, batch
SEED = [
    ("Paracetamol 500mg", "Analgesic", 120, 1.20, "2027-06-30", "PAR-001"),
    ("Amoxicillin 250mg", "Antibiotic", 45, 8.50, "2026-12-20", "AMX-001"),
    ("Metformin 500mg", "Antidiabetic", 8, 3.00, "2027-05-31", "MET-001"),
    ("Omeprazole 20mg", "Antacid", 60, 6.00, "2027-03-15", "OME-001"),
    ("Warfarin 5mg", "Anticoagulant", 25, 12.00, "2027-01-31", "WAR-001"),
    ("Aspirin 75mg", "Antiplatelet", 30, 2.00, "2027-02-28", "ASP-001"),
]


def get_conn() -> sqlite3.Connection:
    path = Path(os.environ.get("DB_PATH", "/tmp/app.db"))
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    conn.execute("""CREATE TABLE IF NOT EXISTS medicines (
        id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL,
        category TEXT NOT NULL, stock INTEGER NOT NULL CHECK (stock >= 0),
        price_bdt REAL NOT NULL CHECK (price_bdt >= 0),
        expiry_date TEXT NOT NULL, batch TEXT NOT NULL)""")
    if conn.execute("SELECT COUNT(*) FROM medicines").fetchone()[0] == 0:
        conn.executemany("INSERT INTO medicines (name, category, stock, price_bdt, expiry_date, batch) "
                         "VALUES (?, ?, ?, ?, ?, ?)", SEED)
    conn.commit()
    return conn


def _d(row): return dict(row)


class MedicineIn(BaseModel):
    name: str = Field(min_length=1)
    category: str = Field(min_length=1)
    stock: int = Field(ge=0)
    price_bdt: float = Field(ge=0)
    expiry_date: date
    batch: str = Field(min_length=1)


class InteractionIn(BaseModel):
    medicines: list[str] = Field(min_length=1)


class RefillIn(BaseModel):
    medicine_id: int = Field(gt=0)
    quantity: int = Field(gt=0)


@app.get("/")
def root():
    return {"name": "Medifolio — eFolio Medicine",
            "tagline": "Pharmacy medicine inventory with AI interaction checker",
            "docs": "/docs", "disclaimer": DISCLAIMER}


@app.get("/health")
def health(): return {"status": "ok"}


@app.get("/medicines")
def list_medicines():
    with get_conn() as c:
        return [_d(r) for r in c.execute("SELECT * FROM medicines ORDER BY name")]


@app.post("/medicines", status_code=201)
def create_medicine(med: MedicineIn):
    with get_conn() as c:
        cur = c.execute("INSERT INTO medicines (name, category, stock, price_bdt, expiry_date, batch) "
                        "VALUES (?, ?, ?, ?, ?, ?)",
                        (med.name, med.category, med.stock, med.price_bdt,
                         med.expiry_date.isoformat(), med.batch))
        c.commit()
        return _d(c.execute("SELECT * FROM medicines WHERE id=?", (cur.lastrowid,)).fetchone())


@app.get("/medicines/{medicine_id}")
def get_medicine(medicine_id: int):
    with get_conn() as c:
        row = c.execute("SELECT * FROM medicines WHERE id=?", (medicine_id,)).fetchone()
    if row is None:
        raise HTTPException(404, "Medicine not found")
    return _d(row)


@app.get("/expiry-alerts")
def expiry_alerts(within_days: int = 90):
    today = date.today()
    with get_conn() as c:
        rows = c.execute("SELECT * FROM medicines WHERE expiry_date <= ? ORDER BY expiry_date",
                         ((today + timedelta(days=within_days)).isoformat(),)).fetchall()
    return [{**_d(r), "days_left": (date.fromisoformat(r["expiry_date"]) - today).days} for r in rows]


@app.post("/check-interactions")
def interaction_check(payload: InteractionIn):
    return check_interactions(payload.medicines)


@app.get("/refills")
def list_refills():
    today, limit = date.today(), (date.today() + timedelta(days=REFILL_EXPIRY_DAYS)).isoformat()
    with get_conn() as c:
        rows = c.execute("SELECT * FROM medicines WHERE stock <= ? OR expiry_date <= ? ORDER BY stock, expiry_date",
                         (LOW_STOCK, limit)).fetchall()
    return [{**_d(r), "days_left": (date.fromisoformat(r["expiry_date"]) - today).days,
             "low_stock": r["stock"] <= LOW_STOCK, "expiring_soon": r["expiry_date"] <= limit} for r in rows]


@app.post("/refills")
def create_refill(payload: RefillIn):
    with get_conn() as c:
        if c.execute("SELECT 1 FROM medicines WHERE id=?", (payload.medicine_id,)).fetchone() is None:
            raise HTTPException(404, "Medicine not found")
        c.execute("UPDATE medicines SET stock = stock + ? WHERE id=?",
                  (payload.quantity, payload.medicine_id))
        c.commit()
        return _d(c.execute("SELECT * FROM medicines WHERE id=?", (payload.medicine_id,)).fetchone())

@app.get("/ui")
def ui():
    return FileResponse(os.path.join(os.path.dirname(__file__), "..", "static", "index.html"))
