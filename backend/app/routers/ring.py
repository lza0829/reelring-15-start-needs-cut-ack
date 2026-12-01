from __future__ import annotations
from fastapi import APIRouter
from app.db import db
from app.services.common import row_dict
from app.services.ring import ring_face

router = APIRouter(tags=["环面"])


@router.get("/环面")
def face(camera_id: int = 1):
    with db() as conn:
        return ring_face(conn, camera_id)


@router.get("/片段")
def segments():
    with db() as conn:
        rows = conn.execute(
            """SELECT s.*, c.name AS camera_name
               FROM segments s JOIN cameras c ON c.id=s.camera_id
               ORDER BY s.id DESC"""
        ).fetchall()
        return [row_dict(r) for r in rows]


@router.get("/索引")
def index_lines():
    with db() as conn:
        rows = conn.execute(
            """SELECT i.*, s.seq, s.slot_no, s.state AS seg_state, s.frames, c.name AS camera_name
               FROM index_lines i
               JOIN segments s ON s.id=i.segment_id
               JOIN cameras c ON c.id=s.camera_id
               ORDER BY i.id DESC"""
        ).fetchall()
        return [row_dict(r) for r in rows]
