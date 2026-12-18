"""Local-only controls for a supervised Elecare installation."""

import json
import logging
import os
import secrets
import threading
from pathlib import Path

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel

from manager import latest_release, stage, version_key

VERSION = json.loads(Path(__file__).with_name("package.json").read_bytes())["version"]
router = APIRouter(prefix="/api/update")


class Updater:
    def __init__(self):
        self.lock = threading.RLock()
        self.token = secrets.token_hex(32)
        self.root = None
        self.restart = None
        self.release = None
        self.status = "idle"
        self.message = "Chưa kiểm tra phiên bản."
        if os.getenv("ELECARE_RECOVERED"):
            self.status = "error"
            self.message = "Bản mới không khởi động được. Đã quay lại bản cũ."

    def configure(self, root, restart):
        self.root, self.restart = root, restart

    @property
    def restarting(self):
        return self.status == "restarting"

    def response(self):
        with self.lock:
            return JSONResponse(
                {
                    "version": VERSION,
                    "latest": self.release["version"] if self.release else None,
                    "managed": self.root is not None,
                    "status": self.status,
                    "message": self.message,
                    "token": self.token,
                    "boot": os.getenv("ELECARE_BOOT_ID"),
                },
                headers={"Cache-Control": "no-store"},
            )

    def check(self):
        with self.lock:
            if not self.root or self.status in ("installing", "restarting"):
                return self.response()
        release = latest_release()
        with self.lock:
            if self.status not in ("installing", "restarting"):
                self.release = release if version_key(release["version"]) >= version_key(VERSION) else None
                self.status = "idle"
                self.message = "Đã dùng bản mới nhất"
            return self.response()

    def begin(self, version):
        with self.lock:
            if self.status in ("installing", "restarting"):
                return self.response()
            if not self.root or not self.release or self.release["version"] != version:
                raise HTTPException(409, "Vui lòng kiểm tra lại phiên bản.")
            if version_key(version) <= version_key(VERSION):
                raise HTTPException(409, "Đã dùng bản mới nhất.")
            self.status = "installing"
            self.message = "Đang chuẩn bị bản mới…"
            threading.Thread(target=self.install, args=(self.release,), daemon=True).start()
            return self.response()

    def progress(self, message):
        with self.lock:
            self.message = message

    def install(self, release):
        try:
            target = stage(self.root, release, self.progress)
            with self.lock:
                self.status = "restarting"
                self.message = "Đang sao lưu thư viện và khởi động lại…"
                self.restart(target)
        except Exception:
            logging.getLogger(__name__).exception("Elecare update failed")
            with self.lock:
                self.status = "error"
                self.message = (
                    "Cài đặt thất bại. Bản hiện tại vẫn hoạt động. Kiểm tra mạng và dung lượng trống."
                )


updater = Updater()


@router.get("")
def info():
    return updater.response()


@router.get("/check")
def check():
    try:
        return updater.check()
    except (OSError, ValueError, TypeError, KeyError, AttributeError) as exc:
        raise HTTPException(503, "Chưa tải được phiên bản từ GitHub.") from exc


class UpdateRequest(BaseModel):
    version: str


@router.post("")
def update(request: Request, body: UpdateRequest):
    host = request.headers.get("host", "")
    local = request.client and request.client.host in ("127.0.0.1", "::1")
    if not local or request.url.hostname not in ("localhost", "127.0.0.1", "::1"):
        raise HTTPException(403, "Chỉ cập nhật từ máy chạy Elecare.")
    if request.headers.get("origin") != f"http://{host}" or not secrets.compare_digest(
        request.headers.get("x-elecare-token", "").encode(), updater.token.encode()
    ):
        raise HTTPException(403, "Mở lại trang Elecare để tiếp tục.")
    return updater.begin(body.version)
