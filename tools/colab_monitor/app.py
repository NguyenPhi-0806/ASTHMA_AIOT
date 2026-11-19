#!/usr/bin/env python3
"""Theo doi tien trinh train Colab va hien thong bao trinh duyet.

Khong can package ngoai. Chay:
    python3 tools/colab_monitor/app.py --session trainab

Mo http://127.0.0.1:8765, bam "Bat thong bao" de duoc bao khi xong.
"""

import argparse
import json
import os
import re
import subprocess
import threading
import time
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

HERE = Path(__file__).resolve().parent
ENV = dict(os.environ)
ENV["PATH"] = str(Path.home() / ".local/bin") + os.pathsep + ENV.get("PATH", "")


def run_cli(args, timeout=60):
    p = subprocess.run(
        ["colab", *args], env=ENV, capture_output=True, text=True, timeout=timeout
    )
    if p.returncode:
        raise RuntimeError(p.stderr.strip() or p.stdout.strip() or "colab failed")
    return p.stdout.strip()


def arm_dir(tag):
    return "train" + tag[0].upper() + tag[1:]


class Collector:
    def __init__(self, session, remote_root, out_dir, arms, interval):
        self.session = session
        self.remote_root = remote_root.rstrip("/")
        self.out_dir = Path(out_dir)
        self.out_dir.mkdir(parents=True, exist_ok=True)
        self.arms = arms
        self.interval = interval
        self.cache = {}
        self.lock = threading.Lock()
        self.state = {"arms": [], "status": "?", "error": None, "updated": 0}

    def _status(self):
        txt = run_cli(["status", "-s", self.session])
        m = re.search(r"Status:\s*([A-Za-z]+)", txt)
        last = re.search(r"Last Execution:\s*(.+)", txt)
        if "not found" in txt.lower():
            status = "missing"
        else:
            status = m.group(1).lower() if m else "unknown"
        return {
            "raw": txt.replace("\n", " | "),
            "status": status,
            "last": last.group(1).strip() if last else "",
        }

    def _ls(self, path):
        try:
            return {ln.strip().rstrip("/") for ln in run_cli(["ls", "-s", self.session, path]).splitlines() if ln.strip()}
        except (RuntimeError, subprocess.TimeoutExpired):
            return set()

    def _metrics(self, tag, files):
        metric_name = f"{tag}_metrics.json"
        local = self.out_dir / metric_name
        if metric_name not in files:
            return None
        if metric_name not in self.cache:
            try:
                run_cli([
                    "download", "-s", self.session,
                    f"{self.remote_root}/{arm_dir(tag)}/{metric_name}", str(local),
                ])
            except Exception:
                return None
            if local.exists():
                try:
                    self.cache[metric_name] = json.loads(local.read_text())
                except (ValueError, OSError):
                    pass
        return self.cache.get(metric_name)

    def snapshot(self):
        st = self._status()
        root_files = self._ls(self.remote_root)
        arms = []
        for label, tag in self.arms:
            metrics = None
            d = arm_dir(tag)
            if d not in root_files:
                phase = "pending"
            else:
                files = self._ls(f"{self.remote_root}/{d}")
                metrics = self._metrics(tag, files)
                if metrics is not None:
                    phase = "done"
                elif "features.npz" in files:
                    phase = "training"
                else:
                    phase = "features"
            arms.append({
                "label": label, "tag": tag, "dir": d, "phase": phase,
                "metrics": metrics,
            })
        if st["status"] == "missing":
            for arm in arms:
                tag = arm["tag"]
                key = f"{tag}_metrics.json"
                m = self.cache.get(key)
                if m is None:
                    local = self.out_dir / key
                    if local.exists():
                        try:
                            m = json.loads(local.read_text())
                            self.cache[key] = m
                        except (ValueError, OSError):
                            pass
                if m is not None:
                    arm["phase"], arm["metrics"] = "done", m
                else:
                    arm["phase"] = "missing"
        split_hash = []
        try:
            log = run_cli(["log", "-s", self.session, "-n", "400"])
            split_hash = [ln.strip() for ln in log.splitlines() if "SPLIT_HASH" in ln]
        except Exception:
            pass
        local_hash = self.out_dir / "split_hash.txt"
        if local_hash.exists():
            for ln in local_hash.read_text().splitlines():
                if "SPLIT_HASH" in ln and ln.strip() not in split_hash:
                    split_hash.append(ln.strip())
        return {
            "session": self.session,
            "status": st["status"],
            "raw": st["raw"],
            "last": st["last"],
            "arms": arms,
            "split_hash": split_hash,
            "updated": time.time(),
            "error": None,
        }

    def refresh_loop(self):
        while True:
            try:
                snap = self.snapshot()
            except Exception as exc:  # network / CLI hickup
                with self.lock:
                    snap = dict(self.state)
                    snap["error"] = f"CLI tam thoi: {exc}"
                self.state = snap
            with self.lock:
                self.state = snap
            time.sleep(self.interval)

    def get(self):
        with self.lock:
            return dict(self.state)


class Handler(BaseHTTPRequestHandler):
    collector: Collector
    interval: int = 10

    def _send(self, body, ctype):
        data = body.encode() if isinstance(body, str) else body
        self.send_response(200)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        path = self.path.split("?", 1)[0]
        if path.startswith("/api/status"):
            self._send(json.dumps(self.collector.get(), ensure_ascii=False), "application/json")
        elif path in ("/", "/index.html"):
            self._send((HERE / "index.html").read_text(), "text/html; charset=utf-8")
        else:
            self.send_error(404)

    def log_message(self, format, *args):
        pass


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--session", default=os.getenv("SESSION", "trainab"))
    ap.add_argument("--remote-root", default="/content/retrain")
    ap.add_argument("--out", default=str(Path.home() / "Downloads/AI_Train/colab_ab_result"))
    ap.add_argument("--port", type=int, default=8765)
    ap.add_argument("--interval", type=int, default=10)
    ap.add_argument("--no-browser", action="store_true")
    ap.add_argument("--arms", default="Giữ SPRsound:v9same,Bỏ SPRsound:v11same",
                    help="danh sách 'label:tag', phân cách bằng dấu phẩy")
    a = ap.parse_args()

    arms = []
    for part in a.arms.split(","):
        label, _, tag = part.strip().partition(":")
        if tag:
            arms.append((label.strip(), tag.strip()))
    if not arms:
        arms = [("Giữ SPRsound", "v9same"), ("Bỏ SPRsound", "v11same")]
    c = Collector(a.session, a.remote_root, a.out, arms, a.interval)
    Handler.collector = c
    Handler.interval = a.interval
    threading.Thread(target=c.refresh_loop, daemon=True).start()

    url = f"http://127.0.0.1:{a.port}"
    print(f"Monitor: {url}  (session={a.session}, moi {a.interval}s)")
    if not a.no_browser:
        threading.Timer(0.7, lambda: webbrowser.open(url)).start()
    ThreadingHTTPServer(("127.0.0.1", a.port), Handler).serve_forever()


if __name__ == "__main__":
    main()
