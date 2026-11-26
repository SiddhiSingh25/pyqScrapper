import json
import subprocess
import sys
import threading
from collections import deque
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit


PROJECT_DIR = Path(__file__).resolve().parent
MAIN_SCRIPT = PROJECT_DIR / "main.py"
INDEX_FILE = PROJECT_DIR / "index.html"
HOST = "127.0.0.1"
PORT = 8000
MAX_LOG_LINES = 1500

_state_lock = threading.Lock()
_process = None
_logs = deque(maxlen=MAX_LOG_LINES)


def _capture_output(process):
    if process.stdout is None:
        return

    try:
        for line in process.stdout:
            with _state_lock:
                _logs.append(line)
    finally:
        process.stdout.close()


def _status():
    with _state_lock:
        if _process is None:
            state = "idle"
            exit_code = None
        else:
            exit_code = _process.poll()
            if exit_code is None:
                state = "running"
            elif exit_code == 0:
                state = "completed"
            else:
                state = "failed"

        return {
            "status": state,
            "exitCode": exit_code,
            "logs": list(_logs),
        }


def _start_scraper():
    global _process

    with _state_lock:
        if _process is not None and _process.poll() is None:
            return 409, {"message": "The scraper is already running."}

        _logs.clear()
        try:
            process = subprocess.Popen(
                [sys.executable, "-u", str(MAIN_SCRIPT)],
                cwd=str(PROJECT_DIR),
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                encoding="utf-8",
                errors="replace",
                bufsize=1,
            )
        except OSError as error:
            return 500, {"message": f"Could not start the scraper: {error}"}

        _process = process
        threading.Thread(
            target=_capture_output,
            args=(process,),
            daemon=True,
        ).start()

    return 202, {"message": "Scraper started."}


class RequestHandler(BaseHTTPRequestHandler):
    def _send(self, status_code, body, content_type):
        self.send_response(status_code)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _send_json(self, status_code, payload):
        body = json.dumps(payload).encode("utf-8")
        self._send(status_code, body, "application/json; charset=utf-8")

    def do_GET(self):
        path = urlsplit(self.path).path

        if path == "/api/status":
            self._send_json(200, _status())
            return

        if path in {"/", "/index.html"}:
            try:
                body = INDEX_FILE.read_bytes()
            except OSError as error:
                self._send_json(
                    500,
                    {"message": f"Could not read the web page: {error}"},
                )
                return

            self._send(200, body, "text/html; charset=utf-8")
            return

        self._send_json(404, {"message": "Not found."})

    def do_POST(self):
        if urlsplit(self.path).path != "/api/start":
            self._send_json(404, {"message": "Not found."})
            return

        host = self.headers.get("Host", "").lower()
        if host not in {f"{HOST}:{PORT}", f"localhost:{PORT}"}:
            self._send_json(403, {"message": "Requests must use the local web address."})
            return

        origin = self.headers.get("Origin")
        if origin and origin != f"http://{host}":
            self._send_json(403, {"message": "Cross-origin requests are not allowed."})
            return

        status_code, payload = _start_scraper()
        self._send_json(status_code, payload)

    def log_message(self, format_string, *args):
        print(f"{self.address_string()} - {format_string % args}")


if __name__ == "__main__":
    server = ThreadingHTTPServer((HOST, PORT), RequestHandler)
    print(f"Open http://{HOST}:{PORT} to start the scraper.")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nWeb server stopped.")
    finally:
        server.server_close()
