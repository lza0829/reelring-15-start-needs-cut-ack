"""掉电之后再次开录的验收脚本。

本次所听的门槛是「先核销」：这台机位还有未核销的掉电痕时，
按开录必须失败、机位保持停录；核销只消掉电痕的未核销状态，
不删空洞片段行、不动圆盘上那个空洞；核销完再开录才成功。

脚本通过 HTTP 走与页面相同的接口（机位、掉电、采集、环面、片段），
并用真实进程拉起/掐断服务来核对重启与核销中断后的状态。
"""

from __future__ import annotations

import os
import socket
import subprocess
import sys
import threading
import time
from pathlib import Path

import httpx
import pytest

BACKEND = Path(__file__).resolve().parents[1]
FRONT = 1
REAR = 2


def _free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


class Server:
    """一段真实的 uvicorn 进程，库文件放在每个测试自己的临时目录里。"""

    def __init__(self, db_path: Path):
        self.db_path = db_path
        self.log_path = db_path.with_suffix(".log")
        self.port = _free_port()
        self.proc: subprocess.Popen | None = None
        self._log = None

    @property
    def base(self) -> str:
        return f"http://127.0.0.1:{self.port}/api"

    def start(self, extra_env: dict | None = None) -> "Server":
        env = os.environ.copy()
        env.update(
            {
                "REELRING_DB": str(self.db_path),
                "PYTHONPATH": str(BACKEND),
                "PYTHONUNBUFFERED": "1",
            }
        )
        env.pop("REELRING_ACK_FAULT", None)
        env.pop("REELRING_ACK_FAULT_MARKER", None)
        if extra_env:
            env.update(extra_env)
        self._log = open(self.log_path, "ab")
        self.proc = subprocess.Popen(
            [
                sys.executable,
                "-m",
                "uvicorn",
                "app.main:app",
                "--host",
                "127.0.0.1",
                "--port",
                str(self.port),
                "--log-level",
                "warning",
            ],
            cwd=str(BACKEND),
            env=env,
            stdout=self._log,
            stderr=subprocess.STDOUT,
        )
        deadline = time.time() + 45
        while time.time() < deadline:
            if self.proc.poll() is not None:
                raise RuntimeError(
                    "服务没能拉起：\n" + self.log_path.read_text(encoding="utf-8", errors="replace")
                )
            try:
                if httpx.get(self.base + "/健康", timeout=0.5).status_code == 200:
                    return self
            except Exception:
                time.sleep(0.1)
        self.stop()
        raise RuntimeError(
            "服务拉起超时：\n" + self.log_path.read_text(encoding="utf-8", errors="replace")
        )

    def start_with_retry(self, extra_env: dict | None = None) -> "Server":
        try:
            return self.start(extra_env)
        except RuntimeError:
            # 端口被上一段进程占着时换一个端口再拉一次
            self.port = _free_port()
            return self.start(extra_env)

    def stop(self, kill: bool = False) -> None:
        if self.proc is not None and self.proc.poll() is None:
            if kill:
                self.proc.kill()
            else:
                self.proc.terminate()
            try:
                self.proc.wait(timeout=15)
            except subprocess.TimeoutExpired:
                self.proc.kill()
                self.proc.wait(timeout=10)
        self.proc = None
        if self._log is not None:
            self._log.close()
            self._log = None

    def restart(self, extra_env: dict | None = None) -> "Server":
        self.stop()
        self.port = _free_port()
        return self.start_with_retry(extra_env)


@pytest.fixture()
def srv(tmp_path: Path):
    server = Server(tmp_path / "reelring.db").start()
    try:
        yield server
    finally:
        server.stop()


# ---------- 走页面的动作 ----------


def _get(s: Server, path: str) -> httpx.Response:
    return httpx.get(s.base + path, timeout=10)


def _post(s: Server, path: str, body: dict | None = None) -> httpx.Response:
    return httpx.post(s.base + path, json=body, timeout=10)


def cameras(s: Server) -> dict[int, dict]:
    return {int(c["id"]): c for c in _get(s, "/机位").json()}


def rec_state(s: Server, camera_id: int) -> str:
    return cameras(s)[camera_id]["rec_state"]


def segments(s: Server) -> list[dict]:
    return _get(s, "/片段").json()


def segment(s: Server, segment_id: int) -> dict:
    return next(x for x in segments(s) if int(x["id"]) == segment_id)


def cuts(s: Server) -> list[dict]:
    return _get(s, "/掉电").json()


def cuts_of(s: Server, camera_id: int) -> list[dict]:
    return [c for c in cuts(s) if int(c["camera_id"]) == camera_id]


def ring_slot(s: Server, camera_id: int, slot_no: int) -> dict:
    face = _get(s, f"/环面?camera_id={camera_id}").json()
    return next(x for x in face["slots"] if int(x["slot_no"]) == slot_no)


def start(s: Server, camera_id: int) -> httpx.Response:
    return _post(s, f"/机位/{camera_id}/开录")


def push(s: Server, camera_id: int) -> dict:
    res = _post(s, "/采集/送帧", {"camera_id": camera_id})
    assert res.status_code == 200, res.text
    return res.json()


def cut_power(s: Server, camera_id: int) -> dict:
    res = _post(s, "/掉电", {"camera_id": camera_id})
    assert res.status_code == 200, res.text
    return res.json()


def ack(s: Server, cut_id: int) -> httpx.Response:
    return _post(s, f"/掉电/{cut_id}/核销")


def make_hole(s: Server, camera_id: int = FRONT, frames: int = 2) -> dict:
    """开录、写到第 frames 帧、掉电，返回掉电前正在写的那一段。"""
    assert start(s, camera_id).status_code == 200
    last = None
    for _ in range(frames):
        last = push(s, camera_id)
    assert last is not None
    assert last["state"] == "写入中", last
    assert int(last["frames"]) == frames, last
    cut_power(s, camera_id)
    return segment(s, int(last["id"]))


def walkthrough_snapshot(s: Server) -> dict:
    return {
        "rec": {cid: c["rec_state"] for cid, c in cameras(s).items()},
        "segments": sorted(
            (int(x["id"]), int(x["camera_id"]), int(x["slot_no"]), x["state"], int(x["frames"]))
            for x in segments(s)
        ),
        "cuts": sorted(
            (int(x["id"]), int(x["camera_id"]), x["segment_id"]) for x in cuts(s)
        ),
    }


# ---------- 门槛：「先核销」 ----------


def test_start_is_refused_while_power_cut_is_unacked(srv: Server):
    """还有未核销痕时开录失败，机位保持停录，空洞行不删也不改回写入中。"""
    hole = make_hole(srv)
    assert rec_state(srv, FRONT) == "停录"
    assert hole["state"] == "空洞"
    assert int(hole["frames"]) == 2
    assert segment(srv, int(hole["id"]))["index_state"] == "未提交"
    assert len(cuts_of(srv, FRONT)) == 1

    res = start(srv, FRONT)

    assert res.status_code == 409, res.text
    assert rec_state(srv, FRONT) == "停录"
    kept = segment(srv, int(hole["id"]))
    assert kept["state"] == "空洞"
    assert int(kept["frames"]) == 2
    assert ring_slot(srv, FRONT, int(hole["slot_no"]))["state"] == "空洞"
    assert len(cuts_of(srv, FRONT)) == 1


def test_start_succeeds_after_ack_and_hole_row_stays(srv: Server):
    """核销之后开录才成功；核销只消痕，不删空洞行，圆盘槽仍是空洞。"""
    hole = make_hole(srv)
    cut = cuts_of(srv, FRONT)[0]
    hole_row_before = segment(srv, int(hole["id"]))
    page_before = len(cuts(srv))

    res = ack(srv, int(cut["id"]))

    assert res.status_code == 200, res.text
    # 痕这条记录留在掉电页上，没有被删掉
    assert len(cuts(srv)) == page_before
    # 空洞片段仍在，仍然是空洞，仍占着那个槽
    still = segment(srv, int(hole["id"]))
    assert still["state"] == "空洞"
    assert int(still["frames"]) == int(hole_row_before["frames"]) == 2
    assert ring_slot(srv, FRONT, int(hole["slot_no"]))["state"] == "空洞"

    res = start(srv, FRONT)

    assert res.status_code == 200, res.text
    assert rec_state(srv, FRONT) == "录制中"
    assert segment(srv, int(hole["id"]))["state"] == "空洞"


def test_two_unacked_marks_block_together(srv: Server):
    """两条未核销痕都要挡；核掉一条仍挡，两条都核完才放行。"""
    make_hole(srv)
    # 停录状态下再掉一次电，留下第二条未核销痕
    cut_power(srv, FRONT)
    pending = cuts_of(srv, FRONT)
    assert len(pending) == 2
    first_id, second_id = pending[0]["id"], pending[1]["id"]

    assert start(srv, FRONT).status_code == 409

    assert ack(srv, int(first_id)).status_code == 200
    assert start(srv, FRONT).status_code == 409, "只核掉一条不能放行"

    assert ack(srv, int(second_id)).status_code == 200
    assert start(srv, FRONT).status_code == 200
    assert rec_state(srv, FRONT) == "录制中"


def test_rear_trace_does_not_block_front_and_ack_is_per_camera(srv: Server):
    """后挡有未核销痕不妨碍前挡；核销只动这台机位，不替人开录。"""
    rear_hole = make_hole(srv, REAR)
    assert rec_state(srv, REAR) == "停录"
    assert start(srv, REAR).status_code == 409
    # 后挡的痕不挡前挡
    assert start(srv, FRONT).status_code == 200
    assert rec_state(srv, FRONT) == "录制中"
    assert rec_state(srv, REAR) == "停录"

    rear_cut = cuts_of(srv, REAR)[0]
    assert ack(srv, int(rear_cut["id"])).status_code == 200
    # 核销不是开录
    assert rec_state(srv, REAR) == "停录"
    assert segment(srv, int(rear_hole["id"]))["state"] == "空洞"
    assert start(srv, REAR).status_code == 200
    assert rec_state(srv, REAR) == "录制中"


def test_ack_scope_is_one_trace_of_this_camera(srv: Server):
    """核前挡的痕不动后挡的痕，也不删前挡空洞。"""
    front_hole = make_hole(srv, FRONT)
    rear_hole = make_hole(srv, REAR)
    front_cut = cuts_of(srv, FRONT)[0]
    rear_cut = cuts_of(srv, REAR)[0]

    assert ack(srv, int(front_cut["id"])).status_code == 200

    assert start(srv, FRONT).status_code == 200
    assert start(srv, REAR).status_code == 409
    assert segment(srv, int(front_hole["id"]))["state"] == "空洞"
    assert segment(srv, int(rear_hole["id"]))["state"] == "空洞"
    # 后挡那条痕仍是未核销（用开录行为验证，不依赖具体列）
    assert len(cuts_of(srv, REAR)) == 1
    assert ack(srv, int(rear_cut["id"])).status_code == 200
    assert start(srv, REAR).status_code == 200


def test_start_without_any_trace_uses_original_path(srv: Server):
    """没有掉电痕时，前后挡都照原路直接进入录制中。"""
    assert cuts(srv) == []
    for camera_id in (FRONT, REAR):
        res = start(srv, camera_id)
        assert res.status_code == 200, res.text
        assert rec_state(srv, camera_id) == "录制中"
    pushed = push(srv, REAR)
    assert pushed["state"] == "写入中"


# ---------- 掐断与重启 ----------


def test_restart_keeps_unacked_trace_and_stopped_camera(srv: Server):
    """重启之后，未核销痕还在、机位仍停、空洞仍是空洞，和被掐前一致。"""
    hole = make_hole(srv)
    assert start(srv, FRONT).status_code == 409
    before = walkthrough_snapshot(srv)

    srv.restart()

    after = walkthrough_snapshot(srv)
    assert after == before
    assert rec_state(srv, FRONT) == "停录"
    assert segment(srv, int(hole["id"]))["state"] == "空洞"
    assert start(srv, FRONT).status_code == 409, "重启后未核销痕不能自己消失"


def test_ack_killed_midway_rolls_back(tmp_path: Path):
    """核销到痕已消、机位还没改时掐断：重启后痕回到未核销，机位仍停录。"""
    srv = Server(tmp_path / "reelring.db").start()
    try:
        hole = make_hole(srv)
        cut = cuts_of(srv, FRONT)[0]
        marker = tmp_path / "ack-cleared"
        assert not marker.exists()

        srv.restart(
            {
                "REELRING_ACK_FAULT": "hold",
                "REELRING_ACK_FAULT_MARKER": str(marker),
            }
        )
        assert start(srv, FRONT).status_code == 409

        result: dict = {}

        def do_ack() -> None:
            try:
                result["status"] = httpx.post(
                    srv.base + f"/掉电/{cut['id']}/核销", timeout=90
                ).status_code
            except Exception as exc:  # 进程被掐断，请求自然断开
                result["error"] = exc

        worker = threading.Thread(target=do_ack, daemon=True)
        worker.start()
        deadline = time.time() + 15
        while time.time() < deadline and not marker.exists():
            time.sleep(0.05)
        assert marker.exists(), "核销没有走到‘痕已消、机位还没改’那一步"

        srv.stop(kill=True)
        worker.join(timeout=10)

        srv.start()

        assert rec_state(srv, FRONT) == "停录"
        assert segment(srv, int(hole["id"]))["state"] == "空洞"
        assert ring_slot(srv, FRONT, int(hole["slot_no"]))["state"] == "空洞"
        # 痕回到未核销：开录仍被挡住
        assert start(srv, FRONT).status_code == 409
        # 正常核销一次就放行
        assert ack(srv, int(cut["id"])).status_code == 200
        assert start(srv, FRONT).status_code == 200
    finally:
        srv.stop()


# ---------- 只属于「掉电后再开录」的走查 ----------


def test_power_cut_then_start_again_walkthrough(tmp_path: Path):
    """前挡写到第 2 帧时掉电，走完整条再开录的走查。"""
    srv = Server(tmp_path / "reelring.db").start()
    try:
        # 前挡正在写第 2 帧
        assert start(srv, FRONT).status_code == 200
        seg = None
        for _ in range(2):
            seg = push(srv, FRONT)
        assert seg is not None
        seg_id = int(seg["id"])
        slot_no = int(seg["slot_no"])
        assert seg["state"] == "写入中" and int(seg["frames"]) == 2

        # 掉电：段成空洞、机位停录、掉电页一条未核销
        cut_power(srv, FRONT)
        assert rec_state(srv, FRONT) == "停录"
        assert segment(srv, seg_id)["state"] == "空洞"
        assert len(cuts_of(srv, FRONT)) == 1

        # 马上按开录：门槛是「先核销」，第一次必须拒绝，空洞行不删
        assert start(srv, FRONT).status_code == 409
        assert rec_state(srv, FRONT) == "停录"
        assert segment(srv, seg_id)["state"] == "空洞"
        assert int(segment(srv, seg_id)["frames"]) == 2

        # 再造第二条未核销痕，不能只放行其中一条
        cut_power(srv, FRONT)
        pending = cuts_of(srv, FRONT)
        assert len(pending) == 2
        assert start(srv, FRONT).status_code == 409
        assert ack(srv, int(pending[0]["id"])).status_code == 200
        assert start(srv, FRONT).status_code == 409
        assert ack(srv, int(pending[1]["id"])).status_code == 200
        assert start(srv, FRONT).status_code == 200
        assert rec_state(srv, FRONT) == "录制中"
        assert segment(srv, seg_id)["state"] == "空洞"

        # 后挡没有未核销的痕，开录直接进入录制中
        assert cuts_of(srv, REAR) == []
        assert start(srv, REAR).status_code == 200
        assert rec_state(srv, REAR) == "录制中"

        # 前挡开录、写到第 2 帧时再掉一次电，核销到一半掐断
        push(srv, FRONT)
        assert push(srv, FRONT)["state"] == "写入中"
        cut_power(srv, FRONT)
        crash_cut = cuts_of(srv, FRONT)[0]
        assert rec_state(srv, FRONT) == "停录"
        before = walkthrough_snapshot(srv)
        marker = tmp_path / "walkthrough-ack-cleared"
        srv.restart(
            {
                "REELRING_ACK_FAULT": "hold",
                "REELRING_ACK_FAULT_MARKER": str(marker),
            }
        )
        result: dict = {}

        def do_ack() -> None:
            try:
                result["status"] = httpx.post(
                    srv.base + f"/掉电/{crash_cut['id']}/核销", timeout=90
                ).status_code
            except Exception:
                pass

        worker = threading.Thread(target=do_ack, daemon=True)
        worker.start()
        deadline = time.time() + 15
        while time.time() < deadline and not marker.exists():
            time.sleep(0.05)
        assert marker.exists()
        srv.stop(kill=True)
        worker.join(timeout=10)
        srv.start()

        # 进程拉起后：机位仍是停录，痕回到未核销，和被掐前一致
        assert rec_state(srv, FRONT) == "停录"
        assert walkthrough_snapshot(srv) == before
        assert start(srv, FRONT).status_code == 409

        # 正常核销后开录，再重启仍保持录制中
        assert ack(srv, int(crash_cut["id"])).status_code == 200
        assert start(srv, FRONT).status_code == 200
        assert rec_state(srv, FRONT) == "录制中"
        srv.restart()
        assert rec_state(srv, FRONT) == "录制中"
        assert rec_state(srv, REAR) == "录制中"
    finally:
        srv.stop()
