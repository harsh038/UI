import json
import os
import socket
import subprocess
import sys
import threading
import time
import traceback
import uuid
import webbrowser
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse

try:
    import langcodes
    USE_LANGCODES = True
except Exception:
    USE_LANGCODES = False

try:
    import yt_dlp
except Exception as exc:
    yt_dlp = None
    YT_DLP_IMPORT_ERROR = str(exc)
else:
    YT_DLP_IMPORT_ERROR = None


BASE_DIR = Path(__file__).resolve().parent
STATIC_DIR = BASE_DIR / "web"
HOST = "127.0.0.1"
PORT = 8000
LAST_URL_FILE = BASE_DIR / "last_web_app_url.txt"
DEFAULT_COMPLETED_DIR = BASE_DIR / "completed"

LANGUAGE_MAP = {
    "hi": "Hindi",
    "en": "English",
    "fr": "French",
    "de": "German",
    "es": "Spanish",
    "ru": "Russian",
    "ar": "Arabic",
    "pt": "Portuguese",
    "ja": "Japanese",
    "ko": "Korean",
    "bn": "Bengali",
    "ur": "Urdu",
    "id": "Indonesian",
    "vi": "Vietnamese",
    "tr": "Turkish",
    "pl": "Polish",
    "th": "Thai",
    "zh-Hans": "Chinese (Simplified)",
    "zh-Hant": "Chinese (Traditional)",
}


def build_clean_env():
    env = os.environ.copy()
    for key in [
        "HTTP_PROXY",
        "HTTPS_PROXY",
        "ALL_PROXY",
        "http_proxy",
        "https_proxy",
        "all_proxy",
        "GIT_HTTP_PROXY",
        "GIT_HTTPS_PROXY",
    ]:
        env.pop(key, None)
    return env


def find_available_port(host, preferred_port, max_attempts=25):
    for port in range(preferred_port, preferred_port + max_attempts):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            if sock.connect_ex((host, port)) != 0:
                return port
    raise RuntimeError("Could not find a free port for the web app.")


def resolve_save_folder(folder_value, default_folder):
    if not folder_value:
        return default_folder
    folder = Path(folder_value).expanduser()
    if not folder.is_absolute():
        folder = BASE_DIR / folder
    return folder


def get_language_name(code):
    if USE_LANGCODES:
        try:
            return langcodes.Language.get(code).display_name()
        except Exception:
            pass

    if code in LANGUAGE_MAP:
        return LANGUAGE_MAP[code]

    return code.replace("-", " ").title()


def get_sorted_files(folder_path):
    return sorted(
        (
            file_name
            for file_name in os.listdir(folder_path)
            if os.path.isfile(os.path.join(folder_path, file_name))
        ),
        key=lambda item: os.path.getmtime(os.path.join(folder_path, item)),
    )


def rename_files(folder_path, mode, insert_string=None, position=None, num_chars=None, new_name=None):
    if not os.path.isdir(folder_path):
        raise ValueError(f"The folder '{folder_path}' does not exist.")

    files = get_sorted_files(folder_path)
    if not files:
        return {"renamed_count": 0, "files": []}

    num_digits = len(str(len(files)))
    renamed = []

    for idx, file_name in enumerate(files, start=1):
        old_path = os.path.join(folder_path, file_name)
        _, ext = os.path.splitext(file_name)

        if mode == "remove_chars":
            if num_chars is None or num_chars < 0:
                raise ValueError("Enter a valid number of characters to remove.")
            name = file_name[num_chars:]
        elif mode == "add_prefix":
            name = f"{str(idx).zfill(num_digits)}_{file_name}"
        elif mode == "numbering":
            name = str(idx).zfill(num_digits)
        elif mode == "insert_string":
            if not insert_string:
                raise ValueError("Enter a string to insert.")
            numbered = f"{str(idx).zfill(num_digits)}_{file_name}"
            pos = max(0, min(position or 0, len(numbered)))
            name = numbered[:pos] + insert_string + numbered[pos:]
        elif mode == "replace_name":
            if not new_name:
                raise ValueError("Enter a replacement name.")
            name = f"{str(idx).zfill(num_digits)}_{new_name}"
        else:
            raise ValueError("Unsupported rename mode.")

        new_file_name = f"{name}{ext}"
        new_path = os.path.join(folder_path, new_file_name)

        counter = 1
        while os.path.exists(new_path) and os.path.normcase(new_path) != os.path.normcase(old_path):
            new_file_name = f"{name}_{counter}{ext}"
            new_path = os.path.join(folder_path, new_file_name)
            counter += 1

        os.rename(old_path, new_path)
        renamed.append({"from": file_name, "to": new_file_name})

    return {"renamed_count": len(renamed), "files": renamed}


def fetch_formats(url):
    if not url:
        raise ValueError("Enter a YouTube URL.")

    cmd = [
        sys.executable,
        "-m",
        "yt_dlp",
        "--proxy",
        "",
        "--js-runtimes",
        "node",
        "--remote-components",
        "ejs:github",
        "-J",
        url,
    ]
    result = subprocess.run(cmd, capture_output=True, text=True, env=build_clean_env())

    if result.returncode != 0:
        message = result.stderr.strip() or "Unable to fetch available formats."
        raise RuntimeError(message)

    return json.loads(result.stdout)


def extract_best_languages(data):
    formats = data.get("formats", [])
    lang_best = {}

    for fmt in formats:
        if fmt.get("acodec") == "none":
            continue

        lang = fmt.get("language")
        if not lang:
            continue

        abr = fmt.get("abr") or 0
        if lang not in lang_best or abr > lang_best[lang]["abr"]:
            lang_best[lang] = {"format_id": fmt["format_id"], "abr": abr}

    langs = sorted(lang_best.keys(), key=lambda code: (code != "hi", code))
    return [
        {
            "code": code,
            "name": get_language_name(code),
            "format_id": lang_best[code]["format_id"],
            "abr": lang_best[code]["abr"],
        }
        for code in langs
    ]


class TaskStore:
    def __init__(self):
        self._tasks = {}
        self._lock = threading.Lock()

    def create(self, title):
        task_id = uuid.uuid4().hex
        task = {
            "id": task_id,
            "title": title,
            "status": "queued",
            "logs": [],
            "created_at": time.time(),
            "updated_at": time.time(),
            "result": None,
            "error": None,
        }
        with self._lock:
            self._tasks[task_id] = task
        return task

    def add_log(self, task_id, message):
        with self._lock:
            task = self._tasks[task_id]
            task["logs"].append(message)
            task["updated_at"] = time.time()

    def set_status(self, task_id, status, result=None, error=None):
        with self._lock:
            task = self._tasks[task_id]
            task["status"] = status
            task["updated_at"] = time.time()
            task["result"] = result
            task["error"] = error

    def get(self, task_id):
        with self._lock:
            task = self._tasks.get(task_id)
            if not task:
                return None
            return {
                "id": task["id"],
                "title": task["title"],
                "status": task["status"],
                "logs": list(task["logs"]),
                "created_at": task["created_at"],
                "updated_at": task["updated_at"],
                "result": task["result"],
                "error": task["error"],
            }


TASKS = TaskStore()


def run_background_task(title, runner):
    task = TASKS.create(title)

    def wrapped():
        TASKS.set_status(task["id"], "running")
        try:
            result = runner(lambda message: TASKS.add_log(task["id"], message))
        except Exception as exc:
            TASKS.add_log(task["id"], f"Error: {exc}")
            TASKS.add_log(task["id"], traceback.format_exc())
            TASKS.set_status(task["id"], "failed", error=str(exc))
        else:
            TASKS.set_status(task["id"], "completed", result=result)

    thread = threading.Thread(target=wrapped, daemon=True)
    thread.start()
    return task["id"]


def download_audio_task(url, format_id, save_folder=None):
    if not url:
        raise ValueError("Enter a YouTube URL.")
    if not format_id:
        raise ValueError("Select a language before downloading.")

    def runner(log):
        destination = resolve_save_folder(save_folder, DEFAULT_COMPLETED_DIR)
        destination.mkdir(parents=True, exist_ok=True)
        log(f"Saving mp3 files to {destination}")
        log("Starting audio download...")
        cmd = [
            sys.executable,
            "-m",
            "yt_dlp",
            "--proxy",
            "",
            "--js-runtimes",
            "node",
            "--remote-components",
            "ejs:github",
            "-f",
            format_id,
            "-x",
            "-o",
            str(destination / "%(title)s.%(ext)s"),
            "--audio-format",
            "mp3",
            "--audio-quality",
            "0",
            url,
        ]

        process = subprocess.Popen(
            cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            bufsize=1,
            env=build_clean_env(),
        )

        if process.stdout is not None:
            for line in process.stdout:
                text = line.strip()
                if text:
                    log(text)

        return_code = process.wait()
        if return_code != 0:
            raise RuntimeError(f"Audio download failed with exit code {return_code}.")

        log("Audio download finished.")
        return {
            "message": "Audio download completed successfully.",
            "save_folder": str(destination),
        }

    return run_background_task("Audio Download", runner)


def download_playlist_task(url, save_folder):
    if yt_dlp is None:
        raise RuntimeError(f"yt_dlp is not available: {YT_DLP_IMPORT_ERROR}")
    if not url:
        raise ValueError("Enter a video or playlist URL.")
    if not save_folder:
        raise ValueError("Enter a save folder path.")

    def runner(log):
        destination = Path(save_folder).expanduser()
        destination.mkdir(parents=True, exist_ok=True)
        log(f"Saving files to {destination}")

        class UILogger:
            def debug(self, message):
                cleaned = str(message).strip()
                if cleaned:
                    log(cleaned)

            def warning(self, message):
                cleaned = str(message).strip()
                if cleaned:
                    log(f"Warning: {cleaned}")

            def error(self, message):
                cleaned = str(message).strip()
                if cleaned:
                    log(f"Error: {cleaned}")

        def progress_hook(info):
            status = info.get("status")
            if status == "downloading":
                downloaded = info.get("_percent_str", "").strip()
                speed = info.get("_speed_str", "").strip()
                eta = info.get("_eta_str", "").strip()
                parts = [part for part in [downloaded, speed, eta] if part]
                if parts:
                    log(" | ".join(parts))
            elif status == "finished":
                filename = info.get("filename", "file")
                log(f"Finished downloading {Path(filename).name}")

        options = {
            "format": "best[height<=720]",
            "outtmpl": str(destination / "%(title)s.%(ext)s"),
            "nocheckcertificate": True,
            "proxy": "",
            "logger": UILogger(),
            "progress_hooks": [progress_hook],
            "http_headers": {
                "User-Agent": (
                    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                    "AppleWebKit/537.36 (KHTML, like Gecko) "
                    "Chrome/120.0.0.0 Safari/537.36"
                )
            },
        }

        with yt_dlp.YoutubeDL(options) as ydl:
            ydl.download([url])

        log("Playlist download finished.")
        return {"message": "Playlist/video download completed successfully."}

    return run_background_task("Playlist Download", runner)


class AppHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        parsed = urlparse(self.path)
        normalized_path = parsed.path.rstrip("/") or "/"
        page_routes = {
            "/": "index.html",
            "/index": "index.html",
            "/index.html": "index.html",
            "/rename": "rename.html",
            "/rename.html": "rename.html",
            "/audio": "audio.html",
            "/audio.html": "audio.html",
            "/playlist": "playlist.html",
            "/playlist.html": "playlist.html",
        }
        if normalized_path in page_routes:
            return self.serve_file(page_routes[normalized_path], "text/html; charset=utf-8")
        if normalized_path == "/styles.css":
            return self.serve_file("styles.css", "text/css; charset=utf-8")
        if normalized_path == "/app.js":
            return self.serve_file("app.js", "application/javascript; charset=utf-8")
        if normalized_path == "/api/health":
            return self.send_json({"ok": True, "yt_dlp_available": yt_dlp is not None})
        if normalized_path.startswith("/api/tasks/"):
            task_id = normalized_path.rsplit("/", 1)[-1]
            task = TASKS.get(task_id)
            if not task:
                return self.send_json({"error": "Task not found."}, status=HTTPStatus.NOT_FOUND)
            return self.send_json(task)

        self.send_error(HTTPStatus.NOT_FOUND, "Not found")

    def do_POST(self):
        parsed = urlparse(self.path)
        body = self.read_json_body()
        if isinstance(body, tuple):
            message, status = body
            return self.send_json({"error": message}, status=status)

        try:
            if parsed.path == "/api/rename":
                result = rename_files(
                    folder_path=body.get("folder_path", "").strip(),
                    mode=body.get("mode", "").strip(),
                    insert_string=body.get("insert_string", "").strip() or None,
                    position=self.parse_optional_int(body.get("position")),
                    num_chars=self.parse_optional_int(body.get("num_chars")),
                    new_name=body.get("new_name", "").strip() or None,
                )
                return self.send_json(result)

            if parsed.path == "/api/audio/languages":
                data = fetch_formats(body.get("url", "").strip())
                languages = extract_best_languages(data)
                return self.send_json(
                    {
                        "title": data.get("title") or "Untitled video",
                        "languages": languages,
                    }
                )

            if parsed.path == "/api/audio/download":
                task_id = download_audio_task(
                    body.get("url", "").strip(),
                    body.get("format_id", "").strip(),
                    body.get("save_folder", "").strip() or None,
                )
                return self.send_json({"task_id": task_id}, status=HTTPStatus.ACCEPTED)

            if parsed.path == "/api/playlist/download":
                task_id = download_playlist_task(
                    body.get("url", "").strip(),
                    body.get("save_folder", "").strip(),
                )
                return self.send_json({"task_id": task_id}, status=HTTPStatus.ACCEPTED)

        except ValueError as exc:
            return self.send_json({"error": str(exc)}, status=HTTPStatus.BAD_REQUEST)
        except Exception as exc:
            return self.send_json({"error": str(exc)}, status=HTTPStatus.INTERNAL_SERVER_ERROR)

        self.send_error(HTTPStatus.NOT_FOUND, "Not found")

    def parse_optional_int(self, value):
        if value in (None, ""):
            return None
        return int(value)

    def serve_file(self, filename, content_type):
        file_path = STATIC_DIR / filename
        if not file_path.exists():
            return self.send_error(HTTPStatus.NOT_FOUND, "File not found")

        data = file_path.read_bytes()
        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def read_json_body(self):
        try:
            length = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            return ("Invalid content length.", HTTPStatus.BAD_REQUEST)

        raw = self.rfile.read(length) if length > 0 else b"{}"
        try:
            return json.loads(raw.decode("utf-8"))
        except json.JSONDecodeError:
            return ("Request body must be valid JSON.", HTTPStatus.BAD_REQUEST)

    def send_json(self, payload, status=HTTPStatus.OK):
        body = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, format, *args):
        return


def main():
    if not STATIC_DIR.exists():
        raise FileNotFoundError(f"Missing UI directory: {STATIC_DIR}")

    port = find_available_port(HOST, PORT)
    if port != PORT:
        print(f"Port {PORT} is already in use. Starting on port {port} instead.")

    server = ThreadingHTTPServer((HOST, port), AppHandler)
    url = f"http://{HOST}:{port}"
    LAST_URL_FILE.write_text(url, encoding="utf-8")
    print(f"Starting local web app at {url}")
    print(f"Current app URL saved to {LAST_URL_FILE}")

    threading.Timer(1.0, lambda: webbrowser.open(url)).start()

    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopping server...")
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
