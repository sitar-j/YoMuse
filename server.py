"""Local state server: YoMuse talks to this (127.0.0.1 only).

POST /state   {state, emotion, intensity, source, chat_id, chat_title}
GET/POST /extension-settings  two-way settings sync with YoMuse
GET  /state   current state snapshot
GET  /dictionary  emotion keyword dictionary for the extension
POST /lines   trigger-imported lines {version, lines:[...]} (best effort)
POST /lines-heartbeat  monitor page liveness {chat_id} (1/posting cycle)
Only labels travel here; chat text never leaves the browser.
"""
import json
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import core

HERE = Path(__file__).resolve().parent


class StateHub:
    def __init__(self):
        self.lock = threading.Lock()
        self.state = "idle"
        self.emotion = None
        self.emotion_at = 0
        self.intensity = 0.0
        self.source = "init"
        self.chat_id = None
        self.chat_title = None
        self.chat_url = None
        self.extension_seen_at = None
        self.extension_version = None
        self.settings_provider = None   # callable() -> dict
        self.names_provider = None      # callable() -> {"avatar": str}
        self.match_provider = None      # callable() -> match options
        self.settings_listener = None   # callable(dict) -> dict
        self.updated = time.time()
        self.listeners = []          # callable(snapshot)
        self.lines_listener = None   # callable(raw_lines) -> report
        self.last_lines_at = None
        self.last_lines_report = None
        self.lines_heartbeat_at = None     # last monitor-page beat
        self.lines_heartbeat_chat_id = None

    def note_lines_heartbeat(self, chat_id):
        """Record a heartbeat from the one-liner monitor page.

        The app watches this timestamp: while the monitor is
        enabled, a stale beat means the monitor window was closed
        and should be reopened."""
        with self.lock:
            self.lines_heartbeat_at = time.time()
            if chat_id:
                self.lines_heartbeat_chat_id = str(chat_id)[:128]

    def snapshot(self):
        return {"state": self.state, "emotion": self.emotion,
                "emotion_at": self.emotion_at,
                "intensity": self.intensity, "source": self.source,
                "chat_id": self.chat_id, "chat_title": self.chat_title,
                "chat_url": self.chat_url,
                "extension_seen_at": self.extension_seen_at,
                "updated": self.updated,
                "last_lines_at": self.last_lines_at,
                "last_lines_report": self.last_lines_report}

    def update(self, payload):
        with self.lock:
            if payload.get("state") in core.STATES:
                self.state = payload["state"]
            emotion = payload.get("emotion")
            try:
                emotion_at = int(payload.get("emotion_at") or 0)
            except (TypeError, ValueError):
                emotion_at = 0
            # Emotion is an event, not a state: only a newer detection
            # replaces it, so heartbeats cannot keep an old face alive.
            if emotion in core.ALL_EMOTIONS and emotion_at > self.emotion_at:
                self.emotion = emotion
                self.emotion_at = emotion_at
                try:
                    self.intensity = max(0.0, min(1.0,
                                         float(payload.get("intensity", 0.5))))
                except (TypeError, ValueError):
                    self.intensity = 0.5
            self.source = str(payload.get("source", "yomuse"))[:32]
            if payload.get("chat_id"):
                self.chat_id = str(payload["chat_id"])[:128]
            if payload.get("chat_title"):
                self.chat_title = str(payload["chat_title"])[:200]
            url = str(payload.get("chat_url") or "")
            if url.startswith("https://muse.ai/") and len(url) <= 500:
                self.chat_url = url
            if payload.get("source") == "yomuse":
                self.extension_seen_at = time.time()
                if payload.get("version"):
                    self.extension_version = str(payload["version"])[:32]
            self.updated = time.time()
            snap = self.snapshot()
        for fn in self.listeners:
            try:
                fn(snap)
            except Exception:
                pass
        return snap


def make_handler(hub, dictionary_path=None):
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def _send(self, code, obj):
            body = json.dumps(obj, ensure_ascii=False).encode("utf-8")
            self.send_response(code)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Access-Control-Allow-Origin", "*")
            self.send_header("Access-Control-Allow-Private-Network", "true")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def do_OPTIONS(self):
            self.send_response(204)
            self.send_header("Access-Control-Allow-Origin", "*")
            self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
            self.send_header("Access-Control-Allow-Headers", "Content-Type")
            self.send_header("Access-Control-Allow-Private-Network", "true")
            self.end_headers()

        def do_GET(self):
            if self.path == "/state":
                self._send(200, hub.snapshot())
            elif self.path == "/dictionary":
                # Base dictionary + the user's own registrations and
                # disables (1.12), merged per request so edits apply
                # without a restart.  The macro names ride along so
                # the extension can expand $avatar / $user itself.
                data = core.effective_dictionary(dictionary_path)
                user_dict = core.load_user_dictionary()
                names = hub.names_provider() if hub.names_provider \
                    else {}
                data["macros"] = {
                    "avatar": names.get("avatar", ""),
                    "user": user_dict.get("user_name", ""),
                }
                data["settings"] = hub.match_provider() \
                    if hub.match_provider else {}
                data["overrides"] = user_dict.get("overrides", {})
                self._send(200, data)
            elif self.path == "/extension-settings":
                data = hub.settings_provider() if hub.settings_provider else {}
                hub.extension_seen_at = time.time()
                self._send(200, data)
            elif self.path == "/health":
                self._send(200, {"ok": True, "app": "yomuse-home"})
            else:
                self._send(404, {"error": "not found"})

        def do_POST(self):
            try:
                length = int(self.headers.get("Content-Length", 0))
                payload = json.loads(self.rfile.read(length) or b"{}")
            except Exception:
                self._send(400, {"error": "bad json"})
                return
            if self.path == "/state":
                self._send(200, hub.update(payload))
            elif self.path == "/extension-settings":
                hub.extension_seen_at = time.time()
                result = hub.settings_listener(payload) \
                    if hub.settings_listener else payload
                self._send(200, {"ok": True, "settings": result})
            elif self.path == "/lines":
                raw = payload.get("lines", [])
                if not isinstance(raw, list):
                    self._send(400, {"error": "lines must be a list"})
                    return
                report = None
                if hub.lines_listener:
                    report = hub.lines_listener(raw, payload.get("source_hash"))
                hub.last_lines_at = time.time()
                hub.last_lines_report = report
                self._send(200, {"ok": True, "report": report})
            elif self.path == "/lines-heartbeat":
                # Liveness beat from the monitor page's content
                # script (once per posting cycle); nothing else
                # rides on it, so the reply stays minimal.
                hub.note_lines_heartbeat(payload.get("chat_id"))
                self._send(200, {"ok": True})
            else:
                self._send(404, {"error": "not found"})

    return Handler


def serve(hub, host="127.0.0.1", port=8931):
    httpd = ThreadingHTTPServer((host, port), make_handler(hub))
    thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    thread.start()
    return httpd
