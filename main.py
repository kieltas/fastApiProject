import os
import json
import threading
from typing import List

from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel

DATA_FILE = os.path.join(os.path.dirname(__file__), "data.json")
LOCK = threading.Lock()

def _ensure_db():
    if not os.path.exists(DATA_FILE):
        with open(DATA_FILE, "w", encoding="utf-8") as f:
            json.dump({"parts": [], "next_id": 1}, f, ensure_ascii=False, indent=2)

def load_db():
    _ensure_db()
    with open(DATA_FILE, "r", encoding="utf-8") as f:
        return json.load(f)

def save_db(db):
    with open(DATA_FILE, "w", encoding="utf-8") as f:
        json.dump(db, f, ensure_ascii=False, indent=2)

class PartIn(BaseModel):
    name: str
    manufacturer: str
    price: float
    in_stock: bool

class PartOut(PartIn):
    id: int

app = FastAPI(
    title="LAB02 - FastAPI (Części samochodowe)",
    description="CRUD API dla części samochodowych, zapis w data.json",
    version="1.0.0"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"]
)

@app.middleware("http")
async def timing_header(request: Request, call_next):
    import time
    start = time.perf_counter()
    response = await call_next(request)
    duration_ms = (time.perf_counter() - start) * 1000.0
    response.headers["X-Process-Time"] = f"{duration_ms:.2f}ms"
    return response

@app.get("/health")
def health():
    return {"status": "ok"}

@app.get("/parts", response_model=List[PartOut])
def list_parts():
    db = load_db()
    return db["parts"]

@app.get("/parts/{part_id}", response_model=PartOut)
def get_part(part_id: int):
    db = load_db()
    for p in db["parts"]:
        if p["id"] == part_id:
            return p
    raise HTTPException(status_code=404, detail="Part not found")

@app.post("/parts", response_model=PartOut, status_code=201)
def create_part(part: PartIn):
    with LOCK:
        db = load_db()
        new_id = int(db.get("next_id", 1))
        record = {"id": new_id, **part.dict()}
        db["parts"].append(record)
        db["next_id"] = new_id + 1
        save_db(db)
        return record

@app.put("/parts/{part_id}", response_model=PartOut)
def update_part(part_id: int, part: PartIn):
    with LOCK:
        db = load_db()
        for i, p in enumerate(db["parts"]):
            if p["id"] == part_id:
                updated = {"id": part_id, **part.dict()}
                db["parts"][i] = updated
                save_db(db)
                return updated
    raise HTTPException(status_code=404, detail="Part not found")

@app.delete("/parts/{part_id}", status_code=204)
def delete_part(part_id: int):
    with LOCK:
        db = load_db()
        for i, p in enumerate(db["parts"]):
            if p["id"] == part_id:
                db["parts"].pop(i)
                save_db(db)
                return
    raise HTTPException(status_code=404, detail="Part not found")
