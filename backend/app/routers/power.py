from __future__ import annotations
from fastapi import APIRouter
from pydantic import BaseModel
from app.db import db
from app.services.common import row_dict
from app.services.ring import power_cut

router = APIRouter(tags=["掉电"])


class CutIn(BaseModel):
    camera_id: int


@router.get("/掉电")
def list_cuts():
    with db() as conn:
        rows = conn.execute(
            """SELECT p.*, c.name AS camera_name
               FROM power_cuts p JOIN cameras c ON c.id=p.camera_id
               ORDER BY p.id DESC"""
        ).fetchall()
        return [row_dict(r) for r in rows]


@router.post("/掉电")
def cut(body: CutIn):
    with db() as conn:
        return power_cut(conn, body.camera_id)
