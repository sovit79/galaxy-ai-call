#!/usr/bin/env python3
"""aicall 웹앱 서버 — 127.0.0.1:8765. Chrome에서 열고 '홈 화면에 추가'하면 앱처럼 쓴다."""
import json
import os
import re
import subprocess
import sys
import threading
import time
import urllib.request
import uuid
from collections import deque
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))   # .../aicall
HOME = os.path.expanduser("~")
STATIC = os.path.join(ROOT, "callai", "static")
AICALL = os.path.join(ROOT, "bin", "aicall")
TOPICALL = os.path.join(HOME, ".local", "share", "aicall")
LOGDIR = os.path.join(HOME, ".aicall", "runs")
HIST = os.path.join(HOME, ".aicall", "history.jsonl")
CONF_PATH = os.path.join(HOME, ".config", "aicall", "config.json")
PORT = int(os.environ.get("AICALL_PORT", "8765"))

DEFAULT_BASE = "https://token-plan.ap-southeast-1.maas.aliyuncs.com/compatible-mode/v1"
DEFAULT_MODEL = "qwen3.8-flash"

LOCK = threading.Lock()
RUNS = {}
ACTIVE = {"id": None}
WATCH = {"id": None}
INBOX = os.path.join(HOME, ".aicall", "inbox")


def config():
    c = {"base_url": DEFAULT_BASE, "model": DEFAULT_MODEL, "api_key": ""}
    if os.path.exists(CONF_PATH):
        try:
            c.update(json.load(open(CONF_PATH)))
        except Exception:
            pass
    for k, env in (("api_key", "AICALL_API_KEY"), ("base_url", "AICALL_BASE_URL"),
                   ("model", "AICALL_MODEL")):
        if os.environ.get(env):
            c[k] = os.environ[env]
    if not c["api_key"]:
        try:
            c["api_key"] = json.load(open(os.path.join(HOME, ".claude", "settings.json")))[
                "env"]["ANTHROPIC_AUTH_TOKEN"]
        except Exception:
            pass
    return c


ENH_SYS = (
    "너는 전화 통화 지시문을 다듬는 편집자다. 거친 지시를 AI 전화 비서가 바로 실행할 브리프로 바꾼다.\n"
    "형식: 한국어 존댓말 지시문, 4줄 이내, 260자 이내, 따옴표/불릿/머리말 없이 본문만.\n"
    "담을 것: 1) 통화 목적 한 문장. 2) 상대에게 물어볼 것(지시에 있는 것만, 최대 3개). "
    "3) 확정해도 되는 범위와 하면 안 되는 것. 4) 끝내는 조건.\n"
    "금지: 지시에 없는 사실(메뉴·가격·업무명·서류·시간·이름)을 지어내기. 모르면 "
    "'상대에게 확인한다'로 남긴다. 같은 말 반복, 과한 수식어.\n"
    "말투: 지시에 말투가 있으면(반말·친구처럼·편하게 / 존댓말·정중히) 브리프 마지막 줄에 "
    "'말투: 반말 유지' 처럼 그대로 적고, 그 지시를 바꾸거나 순화하지 마라."
)


def ask_qwen(messages, model=None, max_tokens=500, timeout=45):
    c = config()
    body = json.dumps({"model": model or c["model"], "messages": messages,
                       "max_tokens": max_tokens, "enable_thinking": False}).encode()
    req = urllib.request.Request(c["base_url"].rstrip("/") + "/chat/completions", data=body,
                                 headers={"Authorization": "Bearer " + c["api_key"],
                                          "Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        d = json.loads(r.read().decode("utf-8", "replace"))
    return (d["choices"][0]["message"].get("content") or "").strip()


def lines_path(rid):
    return os.path.join(LOGDIR, rid + ".log")


def pump(rid, proc):
    path = lines_path(rid)
    with open(path, "a", buffering=1) as f:
        for raw in proc.stdout:
            line = raw.rstrip("\n")
            f.write(line + "\n")
            run = RUNS.get(rid)
            if run:
                run["lines"].append(line)
    code = proc.wait()
    run = RUNS.get(rid)
    if run:
        run["lines"].append(f"[종료] exit={code}")
        run["exit"] = code
    with LOCK:
        if ACTIVE["id"] == rid:
            ACTIVE["id"] = None
        if WATCH["id"] == rid:
            WATCH["id"] = None
    try:
        with open(HIST, "a") as h:
            h.write(json.dumps({"time": time.strftime("%Y-%m-%d %H:%M:%S"), "id": rid,
                                "number": run["number"], "goal": run["goal"],
                                "raw_goal": run.get("raw_goal", run["goal"]),
                                "exit": code}, ensure_ascii=False) + "\n")
    except Exception:
        pass


def state_payload():
    rid = ACTIVE["id"]
    run = RUNS.get(rid) if rid else None
    return {"running": bool(run), "id": rid or "",
            "number": run["number"] if run else "", "goal": run["goal"] if run else "",
            "total": len(run["lines"]) if run else 0}


class H(SimpleHTTPRequestHandler):
    def __init__(self, *a, **kw):
        super().__init__(*a, directory=STATIC, **kw)

    def log_message(self, fmt, *args):
        try:                                    # 접근 로그: 앱이 서버에 붙는지 눈으로 확인용
            p = self.path.split("?")[0]
            if p.startswith("/api/"):
                with open(os.path.join(HOME, ".aicall", "access.log"), "a") as f:
                    f.write(time.strftime("%H:%M:%S") + " " + p + "\n")
        except Exception:
            pass

    def _json(self, obj, code=200):
        body = json.dumps(obj, ensure_ascii=False).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path.startswith("/api/state"):
            return self._json(state_payload())
        if self.path.startswith("/api/log"):
            q = {}
            if "?" in self.path:
                for kv in self.path.split("?", 1)[1].split("&"):
                    if "=" in kv:
                        k, v = kv.split("=", 1)
                        q[k] = v
            rid = q.get("id") or ACTIVE["id"] or ""
            start = int(q.get("from", "0") or 0)
            run = RUNS.get(rid)
            if run:
                lines = list(run["lines"])[start:]
                return self._json({"id": rid, "lines": lines, "next": start + len(lines),
                                   "running": ACTIVE["id"] == rid, "exit": run.get("exit")})
            path = lines_path(rid) if rid else None
            if path and os.path.exists(path):
                with open(path) as f:
                    all_lines = f.read().splitlines()
                return self._json({"id": rid, "lines": all_lines[start:],
                                   "next": len(all_lines), "running": False})
            return self._json({"id": rid, "lines": [], "next": start, "running": False})
        if self.path.startswith("/api/history"):
            out = []
            if os.path.exists(HIST):
                with open(HIST) as f:
                    for ln in deque(f, 12):
                        try:
                            out.append(json.loads(ln))
                        except Exception:
                            pass
            return self._json({"items": list(reversed(out))})
        if self.path.startswith("/api/incoming"):
            rid = WATCH["id"]
            run = RUNS.get(rid) if rid else None
            return self._json({"running": bool(run), "id": rid or "",
                               "total": len(run["lines"]) if run else 0})
        if self.path.startswith("/api/inbox"):
            items = []
            if os.path.isdir(INBOX):
                for name in sorted(os.listdir(INBOX), reverse=True)[:20]:
                    if not name.endswith(".md"):
                        continue
                    try:
                        txt = open(os.path.join(INBOX, name)).read()
                    except Exception:
                        continue
                    summ = ""
                    if "## 요약" in txt:
                        summ = txt.split("## 요약", 1)[1].split("##", 1)[0].strip()
                    items.append({"name": name, "summary": summ, "body": txt[:4000]})
            return self._json({"items": items})
        if self.path == "/":
            self.path = "/index.html"
        return super().do_GET()

    def do_POST(self):
        n = int(self.headers.get("Content-Length") or 0)
        try:
            body = json.loads(self.rfile.read(n) or b"{}")
        except Exception:
            body = {}
        if self.path.startswith("/api/incoming/start"):
            return self._watch_start(body)
        if self.path.startswith("/api/incoming/stop"):
            return self._watch_stop()
        if self.path.startswith("/api/enhance"):
            return self._enhance(body)
        if self.path.startswith("/api/start"):
            return self._start(body)
        if self.path.startswith("/api/stop"):
            return self._stop()
        return self._json({"error": "unknown"}, 404)

    def _enhance(self, body):
        goal = str(body.get("goal", "")).strip()
        number = str(body.get("number", "")).strip()
        if len(goal) < 2:
            return self._json({"error": "지시문을 먼저 적어 주세요"}, 400)
        msgs = [{"role": "system", "content": ENH_SYS},
                {"role": "user", "content": (f"전화번호: {number}\n" if number else "")
                 + "지시문: " + goal}]
        try:
            out = ask_qwen(msgs)
        except Exception as e:
            return self._json({"error": f"모델 호출 실패: {e}"}, 502)
        return self._json({"goal": out.strip().strip('"').strip(), "original": goal})

    def _start(self, body):
        num = re.sub(r"[^0-9+]", "", str(body.get("number", "")))
        goal = str(body.get("goal", "")).strip()
        turns = int(body.get("max_turns") or 8)
        if len(num) < 3:
            return self._json({"error": "번호를 확인해 주세요"}, 400)
        if not goal:
            return self._json({"error": "지시문(프롬프트)을 입력해 주세요"}, 400)
        with LOCK:
            if ACTIVE["id"]:
                return self._json({"error": "이미 통화 중입니다"}, 409)
            rid = time.strftime("%m%d-%H%M%S-") + uuid.uuid4().hex[:4]
            ACTIVE["id"] = rid
        os.makedirs(LOGDIR, exist_ok=True)
        tone = str(body.get("tone") or "auto")
        cmd = [sys.executable, AICALL, "--max-turns", str(max(2, min(turns, 20))),
               "--tone", tone, goal, num]
        proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                text=True, env=dict(os.environ, PYTHONUNBUFFERED="1"), bufsize=1)
        RUNS[rid] = {"proc": proc, "lines": deque(maxlen=800), "started": time.time(),
                     "number": num, "goal": goal,
                     "raw_goal": str(body.get("raw_goal") or goal)}
        threading.Thread(target=pump, args=(rid, proc), daemon=True).start()
        return self._json({"id": rid, "number": num, "ok": True})

    def _watch_start(self, body):
        if WATCH["id"]:
            return self._json({"error": "이미 켜져 있습니다", "id": WATCH["id"]}, 409)
        turns = max(2, min(int(body.get("max_turns") or 10), 30))
        rid = "w" + time.strftime("%m%d-%H%M%S")
        os.makedirs(LOGDIR, exist_ok=True)
        tone = str(body.get("tone") or "auto")
        cmd = [sys.executable, AICALL, "--incoming", "--max-turns", str(turns), "--tone", tone]
        proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                text=True, env=dict(os.environ, PYTHONUNBUFFERED="1"), bufsize=1)
        RUNS[rid] = {"proc": proc, "lines": deque(maxlen=800), "started": time.time(),
                     "number": "-", "goal": "받은 전화 AI 응대"}
        WATCH["id"] = rid
        threading.Thread(target=pump, args=(rid, proc), daemon=True).start()
        return self._json({"id": rid, "ok": True})

    def _watch_stop(self):
        rid = WATCH["id"]
        if not rid:
            return self._json({"ok": True, "note": "꺼져 있음"})
        run = RUNS.get(rid)
        if run:
            try:
                run["proc"].terminate()
            except Exception:
                pass
        WATCH["id"] = None
        return self._json({"ok": True, "id": rid})

    def _stop(self):
        rid = ACTIVE["id"]
        if not rid:
            return self._json({"ok": True, "note": "진행 중인 통화 없음"})
        run = RUNS.get(rid)
        if run:
            try:
                run["proc"].terminate()
            except Exception:
                pass
        time.sleep(0.5)
        try:
            subprocess.run([os.path.join(ROOT, "bin", "rishx"), "input keyevent 6"],
                           capture_output=True, timeout=20)
        except Exception:
            pass
        return self._json({"ok": True, "id": rid})


if __name__ == "__main__":
    os.makedirs(STATIC, exist_ok=True)
    srv = ThreadingHTTPServer(("127.0.0.1", PORT), H)
    print(f"aicall http://127.0.0.1:{PORT}")
    srv.serve_forever()
