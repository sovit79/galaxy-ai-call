#!/usr/bin/env python3
"""aicall 웹앱 서버 — 127.0.0.1:8765. Chrome에서 열고 '홈 화면에 추가'하면 앱처럼 쓴다.

보안 메모: 로컬(127.0.0.1)만 바인드하고, Host/Origin 이 로컬 주소가 아니면 403으로 막는다
(폰 브라우저에서 연 다른 웹페이지가 127.0.0.1 로 전화를 걸게 하는 CSRF·DNS 리바인딩 방지).
POST 본문은 application/json + 64KB 이하만 받는다.
"""
import json
import os
import re
import subprocess
import sys
import threading
import time
import urllib.parse
import urllib.request
import uuid
from collections import deque
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer

VERSION = "1.2.0"
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))   # .../aicall
HOME = os.path.expanduser("~")
STATIC = os.path.join(ROOT, "callai", "static")
AICALL = os.path.join(ROOT, "bin", "aicall")
LOGDIR = os.path.join(HOME, ".aicall", "runs")
HIST = os.path.join(HOME, ".aicall", "history.jsonl")
INBOX = os.path.join(HOME, ".aicall", "inbox")
ACCESS_LOG = os.path.join(HOME, ".aicall", "access.log")
CONF_PATH = os.path.join(HOME, ".config", "aicall", "config.json")
PORT = int(os.environ.get("AICALL_PORT", "8765"))

DEFAULT_BASE = "https://token-plan.ap-southeast-1.maas.aliyuncs.com/compatible-mode/v1"
DEFAULT_MODEL = "qwen3.8-flash"
LANGS = ("ko", "en", "ja", "zh", "es")
RID_RE = re.compile(r"^[0-9A-Za-z_-]{1,40}$")
MAX_BODY = 64 * 1024
MAX_RUNS = 40
HISTORY_LIMIT = 12
ACCESS_LOG_MAX = 512 * 1024
LOCAL_HOSTS = {"127.0.0.1:%d" % PORT, "localhost:%d" % PORT}
LOCAL_ORIGINS = {"http://127.0.0.1:%d" % PORT, "http://localhost:%d" % PORT}

LOCK = threading.Lock()
LOG_LOCK = threading.Lock()
RUNS = {}
ACTIVE = {"id": None}
WATCH = {"id": None}


# ------------------------------------------------------------------ 설정
def _load_config_file():
    if os.path.exists(CONF_PATH):
        try:
            with open(CONF_PATH, encoding="utf-8") as f:
                d = json.load(f)
            if isinstance(d, dict):
                return d
        except Exception:
            pass
    return {}


def config():
    c = {"base_url": DEFAULT_BASE, "model": DEFAULT_MODEL, "api_key": "", "lang": "ko"}
    c.update(_load_config_file())
    for k, env in (("api_key", "AICALL_API_KEY"), ("base_url", "AICALL_BASE_URL"),
                   ("model", "AICALL_MODEL"), ("lang", "AICALL_LANG")):
        if os.environ.get(env):
            c[k] = os.environ[env]
    if not c["api_key"]:
        try:
            with open(os.path.join(HOME, ".claude", "settings.json"), encoding="utf-8") as f:
                c["api_key"] = json.load(f)["env"]["ANTHROPIC_AUTH_TOKEN"]
        except Exception:
            pass
    return c


def save_config(updates):
    cur = _load_config_file()
    cur.update(updates)
    os.makedirs(os.path.dirname(CONF_PATH), exist_ok=True)
    tmp = CONF_PATH + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(cur, f, indent=2, ensure_ascii=False)
    try:
        os.chmod(tmp, 0o600)
    except OSError:
        pass
    os.replace(tmp, CONF_PATH)


def public_config():
    c = config()
    key = c.get("api_key") or ""
    hint = (key[:3] + "…" + key[-4:]) if len(key) > 10 else ("…" if key else "")
    lang = c.get("lang") if c.get("lang") in LANGS else "ko"
    return {"model": c.get("model", DEFAULT_MODEL), "base_url": c.get("base_url", DEFAULT_BASE),
            "has_key": bool(key), "api_key_hint": hint, "lang": lang, "version": VERSION}


# ------------------------------------------------------------------ LLM
ENH_FORMAT = {
    "ko": "형식: 한국어 존댓말 지시문, 4줄 이내, 260자 이내, 따옴표/불릿/머리말 없이 본문만.\n",
    "en": "형식(Format): write the brief in English, max 4 lines, under 260 characters, plain body only — no quotes, bullets or heading.\n",
    "ja": "형식: 日本語の指示文、4줄 이내, 260자 이내, 따옴표·불릿·머리말 없이 본문만.\n",
    "zh": "형식: 用中文写指令, 4行以内, 260字以内, 不要引号、列表或标题, 只写正文。\n",
    "es": "형식(Formato): escribe el brief en español, máx. 4 líneas, menos de 260 caracteres, solo el texto (sin comillas, viñetas ni título).\n",
}

ENH_SYS = (
    "너는 전화 통화 지시문을 다듬는 편집자다. 거친 지시를 AI 전화 비서가 바로 실행할 브리프로 바꾼다.\n"
    "{FORMAT}"
    "담을 것: 1) 통화 목적 한 문장. 2) 상대에게 물어볼 것(지시에 있는 것만, 최대 3개). "
    "3) 확정해도 되는 범위와 하면 안 되는 것. 4) 끝내는 조건.\n"
    "금지: 지시에 없는 사실(메뉴·가격·업무명·서류·시간·이름)을 지어내기. 모르면 "
    "'상대에게 확인한다'로 남긴다. 같은 말 반복, 과한 수식어.\n"
    "말투: 지시에 말투가 있으면(반말·친구처럼·편하게 / 존댓말·정중히) 브리프 마지막 줄에 "
    "'말투: 반말 유지' 처럼 그대로 적고, 그 지시를 바꾸거나 순화하지 마라."
)


def ask_qwen(messages, model=None, max_tokens=500, timeout=45, overrides=None, retries=2):
    c = config()
    for k in ("api_key", "base_url", "model"):
        if overrides and overrides.get(k):
            c[k] = overrides[k]
    data = {"model": model or c["model"], "messages": messages,
            "max_tokens": max_tokens, "enable_thinking": False}
    if c.get("temperature") is not None:
        data["temperature"] = float(c["temperature"])
    body = json.dumps(data).encode()
    last = None
    for attempt in range(max(1, retries)):
        try:
            req = urllib.request.Request(c["base_url"].rstrip("/") + "/chat/completions", data=body,
                                         headers={"Authorization": "Bearer " + c["api_key"],
                                                  "Content-Type": "application/json"})
            with urllib.request.urlopen(req, timeout=timeout) as r:
                d = json.loads(r.read().decode("utf-8", "replace"))
            return (d["choices"][0]["message"].get("content") or "").strip()
        except Exception as e:
            last = e
            if getattr(e, "code", None) in (400, 401, 403):
                break
            if attempt + 1 < retries:
                time.sleep(1.0 + attempt)
    if last is None:
        raise RuntimeError("LLM 호출 실패")
    raise last


# ------------------------------------------------------------------ 실행 관리
def _int(v, default):
    if v is None or v == "":
        return default
    return int(v)


def lines_path(rid):
    return os.path.join(LOGDIR, rid + ".log")


def _add_line(run, line):
    with LOG_LOCK:
        run["lines"].append(line)
        run["total"] = run.get("total", 0) + 1


def _register_run(rid, entry):
    with LOCK:
        RUNS[rid] = entry
        if len(RUNS) > MAX_RUNS:
            for k in list(RUNS):
                if k != rid and RUNS[k].get("exit") is not None:
                    RUNS.pop(k, None)
                    if len(RUNS) <= MAX_RUNS:
                        break


def _terminate(proc, wait=4.0):
    if proc is None:
        return
    try:
        if proc.poll() is None:
            proc.terminate()
            try:
                proc.wait(timeout=wait)
            except Exception:
                proc.kill()
    except Exception:
        pass


def pump(rid, proc):
    path = lines_path(rid)
    try:
        os.makedirs(LOGDIR, exist_ok=True)
        with open(path, "a", buffering=1, encoding="utf-8", errors="replace") as f:
            for raw in proc.stdout:
                line = raw.rstrip("\n")
                f.write(line + "\n")
                run = RUNS.get(rid)
                if run is not None:
                    _add_line(run, line)
    except Exception:
        pass
    code = proc.wait()
    run = RUNS.get(rid)
    if run is not None:
        run["exit"] = code
        _add_line(run, f"[종료] exit={code}")
    with LOCK:
        if ACTIVE["id"] == rid:
            ACTIVE["id"] = None
        if WATCH["id"] == rid:
            WATCH["id"] = None
    try:
        os.makedirs(os.path.dirname(HIST), exist_ok=True)
        entry = {"time": time.strftime("%Y-%m-%d %H:%M:%S"), "id": rid,
                 "number": run["number"] if run else "", "goal": run["goal"] if run else "",
                 "raw_goal": run.get("raw_goal", run["goal"]) if run else "", "exit": code}
        with open(HIST, "a", encoding="utf-8") as h:
            h.write(json.dumps(entry, ensure_ascii=False) + "\n")
    except Exception:
        pass


def read_history(n=HISTORY_LIMIT):
    """history.jsonl 꼬리만 읽어 최근 n개를 돌려준다(파일이 커져도 빠르게)."""
    if not os.path.exists(HIST):
        return []
    try:
        with open(HIST, "rb") as f:
            f.seek(0, os.SEEK_END)
            size = f.tell()
            f.seek(max(0, size - 64 * 1024))
            chunk = f.read().decode("utf-8", "replace")
        out = []
        for ln in chunk.splitlines()[-n:]:
            try:
                out.append(json.loads(ln))
            except Exception:
                pass
        return out
    except Exception:
        return []


def read_inbox(limit=20):
    items = []
    if os.path.isdir(INBOX):
        for name in sorted(os.listdir(INBOX), reverse=True)[:limit]:
            if not name.endswith(".md"):
                continue
            try:
                with open(os.path.join(INBOX, name), encoding="utf-8", errors="replace") as f:
                    txt = f.read()
            except Exception:
                continue
            summ = ""
            if "## 요약" in txt:
                summ = txt.split("## 요약", 1)[1].split("##", 1)[0].strip()
            items.append({"name": name, "summary": summ, "body": txt[:4000]})
    return items


def log_access(path):
    try:
        with LOG_LOCK:
            if os.path.exists(ACCESS_LOG) and os.path.getsize(ACCESS_LOG) > ACCESS_LOG_MAX:
                os.replace(ACCESS_LOG, ACCESS_LOG + ".1")
            os.makedirs(os.path.dirname(ACCESS_LOG), exist_ok=True)
            with open(ACCESS_LOG, "a", encoding="utf-8") as f:
                f.write(time.strftime("%H:%M:%S") + " " + path + "\n")
    except Exception:
        pass


def state_payload():
    rid = ACTIVE["id"]
    run = RUNS.get(rid) if rid else None
    return {"running": bool(run), "id": rid or "",
            "number": run["number"] if run else "", "goal": run["goal"] if run else "",
            "total": run.get("total", len(run["lines"])) if run else 0,
            "version": VERSION}


# ------------------------------------------------------------------ HTTP
class H(SimpleHTTPRequestHandler):
    def __init__(self, *a, **kw):
        super().__init__(*a, directory=STATIC, **kw)

    def log_message(self, fmt, *args):
        try:                                    # 접근 로그: 앱이 서버에 붙는지 눈으로 확인용
            p = self.path.split("?")[0]
            if p.startswith("/api/"):
                log_access(p)
        except Exception:
            pass

    def _json(self, obj, code=200):
        body = json.dumps(obj, ensure_ascii=False).encode()
        try:
            self.send_response(code)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)
        except (BrokenPipeError, ConnectionResetError):
            pass

    def _guard(self):
        host = (self.headers.get("Host") or "").strip().lower()
        if host not in LOCAL_HOSTS:
            self._json({"error": "forbidden host"}, 403)
            return False
        org = (self.headers.get("Origin") or "").strip().lower()
        if org and org not in LOCAL_ORIGINS:
            self._json({"error": "forbidden origin"}, 403)
            return False
        return True

    # ---- GET
    def do_GET(self):
        try:
            if not self._guard():
                return
            parsed = urllib.parse.urlparse(self.path)
            path = parsed.path
            qs = urllib.parse.parse_qs(parsed.query)
            if path == "/api/state":
                return self._json(state_payload())
            if path == "/api/config":
                return self._json(public_config())
            if path == "/api/log":
                return self._log(qs)
            if path == "/api/history":
                return self._json({"items": list(reversed(read_history()))})
            if path in ("/api/incoming", "/api/incoming/state"):
                rid = WATCH["id"]
                run = RUNS.get(rid) if rid else None
                return self._json({"running": bool(run), "id": rid or "",
                                   "total": run.get("total", len(run["lines"])) if run else 0})
            if path == "/api/inbox":
                return self._json({"items": read_inbox()})
            if path == "/":
                self.path = "/index.html"
            return super().do_GET()
        except Exception as e:
            return self._json({"error": "server error: %s" % e}, 500)

    def _log(self, qs):
        rid = (qs.get("id") or [""])[0] or (ACTIVE["id"] or "")
        if rid and not RID_RE.match(rid):
            return self._json({"error": "invalid id"}, 400)
        try:
            start = max(0, int((qs.get("from") or ["0"])[0] or 0))
        except (TypeError, ValueError):
            return self._json({"error": "invalid from"}, 400)
        run = RUNS.get(rid) if rid else None
        if run is not None:
            with LOG_LOCK:
                buf = list(run["lines"])
                total = run.get("total", len(buf))
            first = total - len(buf)
            lines = buf[max(start - first, 0):]
            return self._json({"id": rid, "lines": lines, "next": total,
                               "running": ACTIVE["id"] == rid, "number": run.get("number", ""),
                               "goal": run.get("goal", ""), "exit": run.get("exit")})
        path = lines_path(rid) if rid else None
        if path and os.path.exists(path):
            with open(path, encoding="utf-8", errors="replace") as f:
                all_lines = f.read().splitlines()
            return self._json({"id": rid, "lines": all_lines[start:], "next": len(all_lines),
                               "running": False, "number": "", "goal": ""})
        return self._json({"id": rid, "lines": [], "next": start, "running": False,
                           "number": "", "goal": ""})

    # ---- POST
    def do_POST(self):
        try:
            if not self._guard():
                return
            ctype = (self.headers.get("Content-Type") or "").split(";")[0].strip().lower()
            if ctype and ctype != "application/json":
                return self._json({"error": "unsupported content-type"}, 415)
            try:
                n = int(self.headers.get("Content-Length") or 0)
            except ValueError:
                n = -1
            if n < 0:
                return self._json({"error": "bad content-length"}, 400)
            if n > MAX_BODY:
                return self._json({"error": "body too large"}, 413)
            raw = self.rfile.read(n) if n else b""
            try:
                body = json.loads(raw or b"{}")
            except Exception:
                return self._json({"error": "invalid json"}, 400)
            if not isinstance(body, dict):
                return self._json({"error": "invalid json"}, 400)
            path = urllib.parse.urlparse(self.path).path
            if path == "/api/incoming/start":
                return self._watch_start(body)
            if path == "/api/incoming/stop":
                return self._watch_stop()
            if path == "/api/enhance":
                return self._enhance(body)
            if path == "/api/start":
                return self._start(body)
            if path == "/api/stop":
                return self._stop()
            if path == "/api/config":
                return self._config_post(body)
            if path == "/api/test-llm":
                return self._test_llm(body)
            return self._json({"error": "unknown"}, 404)
        except Exception as e:
            return self._json({"error": "server error: %s" % e}, 500)

    def _resolve_lang(self, body):
        lang = str(body.get("lang") or "").strip()
        if lang in LANGS:
            return lang
        cfg_lang = config().get("lang")
        return cfg_lang if cfg_lang in LANGS else "ko"

    def _enhance(self, body):
        goal = str(body.get("goal", "")).strip()
        number = str(body.get("number", "")).strip()
        if len(goal) < 2:
            return self._json({"error": "지시문을 먼저 적어 주세요"}, 400)
        if len(goal) > 2000:
            return self._json({"error": "지시문이 너무 깁니다"}, 400)
        lang = self._resolve_lang(body)
        msgs = [{"role": "system", "content": ENH_SYS.replace("{FORMAT}", ENH_FORMAT[lang])},
                {"role": "user", "content": (f"전화번호: {number}\n" if number else "")
                 + "지시문: " + goal}]
        try:
            out = ask_qwen(msgs)
        except Exception as e:
            return self._json({"error": f"모델 호출 실패: {e}"}, 502)
        return self._json({"goal": out.strip().strip('"').strip(), "original": goal, "lang": lang})

    def _config_post(self, body):
        updates = {}
        model = str(body.get("model") or "").strip()
        base = str(body.get("base_url") or "").strip()
        key = str(body.get("api_key") or "").strip()
        lang = str(body.get("lang") or "").strip()
        if model:
            if len(model) > 120:
                return self._json({"error": "모델 이름이 너무 깁니다"}, 400)
            updates["model"] = model
        if base:
            if not re.match(r"^https?://", base) or len(base) > 300:
                return self._json({"error": "base_url 은 http(s):// 로 시작해야 합니다"}, 400)
            updates["base_url"] = base
        if key:
            if len(key) > 300:
                return self._json({"error": "API 키가 너무 깁니다"}, 400)
            updates["api_key"] = key
        if lang in LANGS:
            updates["lang"] = lang
        if not updates:
            return self._json({"error": "바꿀 값이 없습니다"}, 400)
        try:
            save_config(updates)
        except Exception as e:
            return self._json({"error": "저장 실패: %s" % e}, 500)
        out = public_config()
        out["ok"] = True
        return self._json(out)

    def _test_llm(self, body):
        overrides = {}
        model = str(body.get("model") or "").strip()
        base = str(body.get("base_url") or "").strip()
        key = str(body.get("api_key") or "").strip()
        if model:
            overrides["model"] = model[:120]
        if base:
            if not re.match(r"^https?://", base):
                return self._json({"ok": False, "error": "base_url 은 http(s):// 로 시작해야 합니다"}, 400)
            overrides["base_url"] = base
        if key:
            overrides["api_key"] = key
        c = config()
        used_model = overrides.get("model") or c.get("model")
        if not (overrides.get("api_key") or c.get("api_key")):
            return self._json({"ok": False, "error": "API 키가 없습니다"}, 400)
        try:
            reply = ask_qwen([{"role": "user", "content": "ping"}], max_tokens=8, timeout=20,
                             overrides=overrides, retries=1)
            return self._json({"ok": True, "model": used_model, "reply": reply[:40]})
        except Exception as e:
            return self._json({"ok": False, "model": used_model, "error": str(e)[:200]}, 502)

    def _start(self, body):
        num = re.sub(r"[^0-9+]", "", str(body.get("number", "")))
        goal = str(body.get("goal", "")).strip()
        if len(num) < 3:
            return self._json({"error": "번호를 확인해 주세요"}, 400)
        if not goal:
            return self._json({"error": "지시문(프롬프트)을 입력해 주세요"}, 400)
        if len(goal) > 2000:
            return self._json({"error": "지시문이 너무 깁니다"}, 400)
        try:
            turns = max(2, min(_int(body.get("max_turns"), 8), 20))
        except (TypeError, ValueError):
            return self._json({"error": "max_turns 는 숫자여야 합니다"}, 400)
        tone = str(body.get("tone") or "auto")
        if tone not in ("auto", "polite", "casual"):
            tone = "auto"
        lang = self._resolve_lang(body)
        with LOCK:
            if ACTIVE["id"]:
                return self._json({"error": "이미 통화 중입니다"}, 409)
            rid = time.strftime("%m%d-%H%M%S-") + uuid.uuid4().hex[:4]
            ACTIVE["id"] = rid
        try:
            os.makedirs(LOGDIR, exist_ok=True)
        except Exception as e:
            with LOCK:
                if ACTIVE["id"] == rid:
                    ACTIVE["id"] = None
            return self._json({"error": "로그 폴더 생성 실패: %s" % e}, 500)
        cmd = [sys.executable, AICALL, "--max-turns", str(turns), "--tone", tone,
               "--lang", lang, goal, num]
        try:
            proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                    text=True, env=dict(os.environ, PYTHONUNBUFFERED="1"),
                                    bufsize=1)
        except Exception as e:
            with LOCK:
                if ACTIVE["id"] == rid:
                    ACTIVE["id"] = None
            return self._json({"error": "aicall 실행 실패: %s" % e}, 500)
        _register_run(rid, {"proc": proc, "lines": deque(maxlen=2000), "total": 0,
                            "started": time.time(), "number": num, "goal": goal,
                            "raw_goal": str(body.get("raw_goal") or goal)[:2000], "exit": None})
        threading.Thread(target=pump, args=(rid, proc), daemon=True).start()
        return self._json({"id": rid, "number": num, "ok": True})

    def _watch_start(self, body):
        try:
            turns = max(2, min(_int(body.get("max_turns"), 10), 30))
        except (TypeError, ValueError):
            return self._json({"error": "max_turns 는 숫자여야 합니다"}, 400)
        tone = str(body.get("tone") or "auto")
        if tone not in ("auto", "polite", "casual"):
            tone = "auto"
        lang = self._resolve_lang(body)
        with LOCK:
            if WATCH["id"]:
                return self._json({"error": "이미 켜져 있습니다", "id": WATCH["id"]}, 409)
            rid = "w" + time.strftime("%m%d-%H%M%S")
            WATCH["id"] = rid                    # 먼저 예약해 동시 요청 경합을 막는다
        try:
            os.makedirs(LOGDIR, exist_ok=True)
            cmd = [sys.executable, AICALL, "--incoming", "--max-turns", str(turns),
                   "--tone", tone, "--lang", lang]
            proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                    text=True, env=dict(os.environ, PYTHONUNBUFFERED="1"),
                                    bufsize=1)
        except Exception as e:
            with LOCK:
                if WATCH["id"] == rid:
                    WATCH["id"] = None
            return self._json({"error": "aicall 실행 실패: %s" % e}, 500)
        _register_run(rid, {"proc": proc, "lines": deque(maxlen=2000), "total": 0,
                            "started": time.time(), "number": "-",
                            "goal": "받은 전화 AI 응대", "exit": None})
        threading.Thread(target=pump, args=(rid, proc), daemon=True).start()
        return self._json({"id": rid, "ok": True})

    def _watch_stop(self):
        with LOCK:
            rid = WATCH["id"]
            WATCH["id"] = None
        if not rid:
            return self._json({"ok": True, "note": "꺼져 있음"})
        run = RUNS.get(rid)
        if run:
            _terminate(run.get("proc"))
        return self._json({"ok": True, "id": rid})

    def _stop(self):
        rid = ACTIVE["id"]
        if not rid:
            return self._json({"ok": True, "note": "진행 중인 통화 없음"})
        run = RUNS.get(rid)
        if run:
            _terminate(run.get("proc"))
        time.sleep(0.4)
        try:
            subprocess.run([os.path.join(ROOT, "bin", "rishx"), "input keyevent 6"],
                           capture_output=True, timeout=20)
        except Exception:
            pass
        return self._json({"ok": True, "id": rid})


if __name__ == "__main__":
    os.makedirs(STATIC, exist_ok=True)
    srv = ThreadingHTTPServer(("127.0.0.1", PORT), H)
    print(f"aicall http://127.0.0.1:{PORT} (v{VERSION})", flush=True)
    srv.serve_forever()
