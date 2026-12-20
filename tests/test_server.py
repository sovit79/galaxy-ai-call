"""callai/server.py HTTP 계약 테스트 — 실제 서버 프로세스를 임시 포트로 띄워 두드린다."""
import http.client
import json
import os
import re
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SERVER = os.path.join(ROOT, "callai", "server.py")
INDEX = os.path.join(ROOT, "callai", "static", "index.html")


def free_port():
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
    s.close()
    return port


class ServerTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.port = free_port()
        cls.home = tempfile.mkdtemp(prefix="aicall-srv-")
        aicall_dir = os.path.join(cls.home, ".aicall")
        os.makedirs(os.path.join(aicall_dir, "runs"))
        with open(os.path.join(aicall_dir, "access.log"), "w", encoding="utf-8") as f:
            f.write("SECRET-ACCESS-LOG-MARKER\n")
        env = dict(os.environ, AICALL_PORT=str(cls.port), USERPROFILE=cls.home, HOME=cls.home,
                   PYTHONUNBUFFERED="1")
        cls.proc = subprocess.Popen([sys.executable, SERVER], stdout=subprocess.PIPE,
                                    stderr=subprocess.STDOUT, text=True, env=env)
        deadline = time.time() + 15
        while time.time() < deadline:
            try:
                code, _ = cls.req("GET", "/api/state")
                if code == 200:
                    return
            except OSError:
                time.sleep(0.2)
        raise RuntimeError("server did not start")

    @classmethod
    def tearDownClass(cls):
        cls.proc.terminate()
        try:
            out = cls.proc.communicate(timeout=5)[0]
        except subprocess.TimeoutExpired:
            cls.proc.kill()
            out = cls.proc.communicate()[0]
        shutil.rmtree(cls.home, ignore_errors=True)
        assert "Traceback" not in out, out[-2000:]

    @classmethod
    def req(cls, method, path, body=None, headers=None):
        h = dict(headers or {})
        data = None
        if body is not None:
            if isinstance(body, (dict, list)):
                data = json.dumps(body).encode()
                h.setdefault("Content-Type", "application/json")
            elif isinstance(body, str):
                data = body.encode()
            else:
                data = body
        conn = http.client.HTTPConnection("127.0.0.1", cls.port, timeout=8)
        try:
            conn.request(method, path, body=data, headers=h)
            r = conn.getresponse()
            raw = r.read().decode("utf-8", "replace")
            return r.status, raw
        finally:
            conn.close()

    def j(self, method, path, body=None, headers=None):
        code, raw = self.req(method, path, body, headers)
        try:
            return code, json.loads(raw)
        except Exception:
            return code, {"_raw": raw}

    def test_01_state(self):
        code, d = self.j("GET", "/api/state")
        self.assertEqual(code, 200)
        self.assertFalse(d["running"])
        self.assertTrue(d.get("version"))

    def test_02_bad_from_is_400_not_crash(self):
        code, d = self.j("GET", "/api/log?from=abc")
        self.assertEqual(code, 400)
        self.assertIn("error", d)
        self.assertEqual(self.req("GET", "/api/state")[0], 200)

    def test_03_bad_max_turns_is_400(self):
        code, d = self.j("POST", "/api/start", {"number": "01012345678", "goal": "hi",
                                                "max_turns": "abc"})
        self.assertEqual(code, 400)
        code, d = self.j("POST", "/api/incoming/start", {"max_turns": "x"})
        self.assertEqual(code, 400)

    def test_04_path_traversal_rid_rejected(self):
        for rid in ("../access", "..%2Faccess", "a/b", "x" * 50):
            code, _ = self.j("GET", "/api/log?id=" + rid)
            self.assertEqual(code, 400, rid)
        code, raw = self.req("GET", "/api/log?id=../access")
        self.assertNotIn("SECRET-ACCESS-LOG-MARKER", raw)

    def test_05_valid_missing_rid_is_empty_200(self):
        code, d = self.j("GET", "/api/log?id=1220-000000-abcd")
        self.assertEqual(code, 200)
        self.assertEqual(d["lines"], [])

    def test_06_csrf_origin_rejected(self):
        code, d = self.j("POST", "/api/start",
                         {"number": "01012345678", "goal": "hi"},
                         headers={"Origin": "https://evil.example"})
        self.assertEqual(code, 403)
        self.assertEqual(self.j("GET", "/api/state")[1]["running"], False)

    def test_07_rebinding_host_rejected(self):
        code, _ = self.j("GET", "/api/state", headers={"Host": "evil.example"})
        self.assertEqual(code, 403)
        code, _ = self.j("GET", "/api/inbox", headers={"Host": "127.0.0.1:1"})
        self.assertEqual(code, 403)

    def test_08_local_origin_allowed(self):
        code, _ = self.j("POST", "/api/incoming/stop",
                         headers={"Origin": "http://127.0.0.1:%d" % self.port,
                                  "Host": "127.0.0.1:%d" % self.port})
        self.assertEqual(code, 200)

    def test_09_text_plain_post_rejected(self):
        code, _ = self.j("POST", "/api/start", '{"number":"010","goal":"x"}',
                         headers={"Content-Type": "text/plain"})
        self.assertEqual(code, 415)

    def test_10_invalid_json_and_big_body(self):
        code, _ = self.j("POST", "/api/start", "{oops", headers={"Content-Type": "application/json"})
        self.assertEqual(code, 400)
        big = {"goal": "x" * 70000}
        code, _ = self.j("POST", "/api/start", big)
        self.assertEqual(code, 413)
        self.assertEqual(self.req("GET", "/api/state")[0], 200)

    def test_11_unknown_route(self):
        self.assertEqual(self.j("GET", "/api/nope")[0], 404)
        self.assertEqual(self.j("POST", "/api/nope", {})[0], 404)

    def test_12_bad_start_inputs(self):
        code, d = self.j("POST", "/api/start", {"number": "12", "goal": "hi"})
        self.assertEqual(code, 400)
        code, d = self.j("POST", "/api/start", {"number": "01012345678", "goal": ""})
        self.assertEqual(code, 400)

    def test_13_config_roundtrip_masks_key(self):
        secret = "sk-test-1234567890abcd"
        code, d = self.j("POST", "/api/config",
                         {"model": "m-test", "base_url": "http://127.0.0.1:9/v1",
                          "api_key": secret})
        self.assertEqual(code, 200)
        self.assertTrue(d["ok"])
        self.assertEqual(d["model"], "m-test")
        self.assertTrue(d["has_key"])
        self.assertNotIn(secret, json.dumps(d))
        cfg_file = os.path.join(self.home, ".config", "aicall", "config.json")
        saved = json.load(open(cfg_file, encoding="utf-8"))
        self.assertEqual(saved["api_key"], secret)
        code, d = self.j("GET", "/api/config")
        self.assertEqual(code, 200)
        self.assertNotIn(secret, json.dumps(d))
        # 빈 키는 기존 키를 유지한다
        code, d = self.j("POST", "/api/config", {"model": "m-test2"})
        self.assertEqual(code, 200)
        self.assertEqual(json.load(open(cfg_file, encoding="utf-8"))["api_key"], secret)

    def test_14_config_validation(self):
        code, _ = self.j("POST", "/api/config", {"base_url": "ftp://x"})
        self.assertEqual(code, 400)
        code, _ = self.j("POST", "/api/config", {})
        self.assertEqual(code, 400)

    def test_15_stop_when_idle(self):
        code, d = self.j("POST", "/api/stop")
        self.assertEqual(code, 200)
        self.assertTrue(d["ok"])
        code, d = self.j("POST", "/api/incoming/stop")
        self.assertEqual(code, 200)

    def test_16_watch_state_route(self):
        code, d = self.j("GET", "/api/incoming/state")
        self.assertEqual(code, 200)
        self.assertFalse(d["running"])

    def test_17_static_shell_served(self):
        code, raw = self.req("GET", "/")
        self.assertEqual(code, 200)
        self.assertIn("Galaxy AI Call", raw)
        for marker in ('id="set_model"', 'id="testbtn"', 'watch_off:', 'notifyDone'):
            self.assertIn(marker, raw)
        code, raw = self.req("GET", "/manifest.json")
        self.assertEqual(code, 200)
        self.assertEqual(json.loads(raw)["id"], "/")

    def test_18_index_script_parses(self):
        node = shutil.which("node")
        if not node:
            self.skipTest("node not installed")
        html = open(INDEX, encoding="utf-8").read()
        script = re.search(r"<script>(.*)</script>", html, re.S).group(1)
        tmp = os.path.join(self.home, "check.js")
        with open(tmp, "w", encoding="utf-8") as f:
            f.write(script)
        p = subprocess.run([node, "--check", tmp], capture_output=True, text=True)
        self.assertEqual(p.returncode, 0, p.stderr[-1000:])


if __name__ == "__main__":
    unittest.main()
