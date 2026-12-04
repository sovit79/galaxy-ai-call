#!/usr/bin/env python3
"""Persistent rish daemon: keeps ONE `rish` process alive so each command costs ~ms
instead of ~1000ms of JVM startup. Listens on a unix socket, one request at a time."""
import json
import os
import re
import select
import socket
import subprocess
import threading
import time

HOME = os.path.expanduser("~")
SOCK_PATH = os.path.join(HOME, ".rishd.sock")
RISH = os.path.join(HOME, "rish")
MARK = re.compile(r"^__RC__(\d+)\s*$")


class Rish:
    def __init__(self):
        self.proc = None
        self.lock = threading.Lock()
        self.start()

    def start(self):
        if self.proc and self.proc.poll() is None:
            return
        self.proc = subprocess.Popen(
            ["/system/bin/sh", RISH],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            bufsize=0,
            text=True,
            env={**os.environ, "RISH_PRESERVE_ENV": "0"},
        )

    def kill(self):
        if self.proc:
            try:
                self.proc.kill()
                self.proc.wait(timeout=5)
            except Exception:
                pass
        self.proc = None

    def run(self, cmd, timeout=45):
        with self.lock:
            self.start()
            try:
                self.proc.stdin.write(cmd + "\n")
                self.proc.stdin.write("echo __RC__$?\n")
                self.proc.stdin.flush()
            except (BrokenPipeError, ValueError):
                self.kill()
                self.start()
                return "", 1
            out = []
            deadline = time.time() + timeout
            fd = self.proc.stdout
            while True:
                remain = deadline - time.time()
                if remain <= 0:
                    # 멈춘 명령이 데몬 전체를 막지 않도록 rish 를 죽이고 새로 띄운다
                    self.kill()
                    try:
                        os.unlink(SOCK_PATH)
                    except OSError:
                        pass
                    os._exit(1)          # 데몬 종료 → 클라이언트가 새로 띄운다
                try:
                    ready, _, _ = select.select([fd], [], [], min(remain, 1.0))
                except Exception:
                    self.kill(); self.start(); return "".join(out), 1
                if not ready:
                    continue
                line = fd.readline()
                if line == "":
                    self.kill()
                    self.start()
                    return "".join(out), 1
                m = MARK.match(line)
                if m:
                    return "".join(out), int(m.group(1))
                out.append(line)

def serve():
    rish = Rish()
    if os.path.exists(SOCK_PATH):
        os.unlink(SOCK_PATH)
    srv = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    srv.bind(SOCK_PATH)
    os.chmod(SOCK_PATH, 0o600)
    srv.listen(8)
    while True:
        conn, _ = srv.accept()
        try:
            data = b""
            while not data.endswith(b"\n"):
                chunk = conn.recv(65536)
                if not chunk:
                    break
                data += chunk
            req = json.loads(data.decode() or "{}")
            out, rc = rish.run(req.get("cmd", ""), req.get("timeout", 120))
            conn.sendall(json.dumps({"out": out, "rc": rc}).encode())
        except Exception as e:  # keep daemon alive
            try:
                conn.sendall(json.dumps({"out": "", "rc": 1, "err": str(e)}).encode())
            except Exception:
                pass
        finally:
            conn.close()


if __name__ == "__main__":
    serve()
