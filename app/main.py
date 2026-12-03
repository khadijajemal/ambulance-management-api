import os
from contextlib import asynccontextmanager, contextmanager
from typing import Literal

import psycopg2
from fastapi import FastAPI, HTTPException
from psycopg2.extras import RealDictCursor
from pydantic import BaseModel

Status = Literal["available", "busy", "offline"]


class AmbulanceCreate(BaseModel):
    name: str
    status: Status = "available"
    location: str


@contextmanager
def get_connection():
    conn = psycopg2.connect(
        host=os.getenv("DB_HOST", "db"),
        port=os.getenv("DB_PORT", "5432"),
        dbname=os.getenv("DB_NAME", "ambulances"),
        user=os.getenv("DB_USER", "appuser"),
        password=os.getenv("DB_PASSWORD", "change_me"),
    )
    try:
        with conn:  # commit if OK, rollback on exception
            yield conn
    finally:
        conn.close()


@asynccontextmanager
async def lifespan(app: FastAPI):
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS ambulances (
                    id SERIAL PRIMARY KEY,
                    name TEXT NOT NULL,
                    status TEXT NOT NULL DEFAULT 'available',
                    location TEXT NOT NULL,
                    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
                )
                """
            )
    yield


app = FastAPI(title="Ambulance Management API", lifespan=lifespan)


@app.get("/")
def home():
    return {"message": "Ambulance API is running"}


@app.get("/health")
def health():
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT 1")
    return {"status": "ok"}


@app.get("/ambulances")
def get_ambulances():
    with get_connection() as conn:
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            cur.execute("SELECT * FROM ambulances ORDER BY id")
            return cur.fetchall()


@app.post("/ambulances", status_code=201)
def create_ambulance(ambulance: AmbulanceCreate):
    with get_connection() as conn:
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            cur.execute(
                """
                INSERT INTO ambulances (name, status, location)
                VALUES (%s, %s, %s)
                RETURNING *
                """,
                (ambulance.name, ambulance.status, ambulance.location),
            )
            return cur.fetchone()


@app.put("/ambulances/{ambulance_id}/status")
def update_status(ambulance_id: int, status: Status):
    with get_connection() as conn:
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            cur.execute(
                "UPDATE ambulances SET status = %s WHERE id = %s RETURNING *",
                (status, ambulance_id),
            )
            result = cur.fetchone()
            if result is None:
                raise HTTPException(404, "Ambulance not found")
            return result


@app.delete("/ambulances/{ambulance_id}")
def delete_ambulance(ambulance_id: int):
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute("DELETE FROM ambulances WHERE id = %s", (ambulance_id,))
            if cur.rowcount == 0:
                raise HTTPException(404, "Ambulance not found")
    return {"message": "Ambulance deleted"}