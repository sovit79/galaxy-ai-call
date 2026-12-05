#!/usr/bin/env python3
"""Persistent rish daemon: keeps ONE `rish` process alive so each command costs ~ms
instead of ~1000ms of JVM startup. Unix socket, one request at a time.

핵심: 바이너리 파이프(os.read)로 읽는다. TextIOWrapper + select 조합은 버퍼에 남은 데이터를
놓쳐서 두 번째 명령부터 응답을 못 받는 사고가 난다. 타임아웃이 나면 rish 를 죽이고 데몬도
종료한다(클라이언트가 다시 띄운다).
"""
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
MARK = re.compile(rb"__RC__(\d+)\r?\n")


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

    def die(self):
        self.kill()
        try:
            os.unlink(SOCK_PATH)
        except OSError:
            pass
        os._exit(1)

    def run(self, cmd, timeout=45):
        with self.lock:
            self.start()
            try:
                self.proc.stdin.write((cmd + "\n").encode())
                self.proc.stdin.write(b"echo __RC__$?\n")
                self.proc.stdin.flush()
            except (BrokenPipeError, ValueError, OSError):
                self.kill()
                self.start()
                return "", 1
            fd = self.proc.stdout.fileno()
            buf = b""
            deadline = time.time() + timeout
            while True:
                remain = deadline - time.time()
                if remain <= 0:
                    self.die()
                try:
                    ready, _, _ = select.select([fd], [], [], min(remain, 1.0))
                except Exception:
                    self.die()
                if not ready:
                    continue
                try:
                    chunk = os.read(fd, 65536)
                except OSError:
                    self.die()
                if not chunk:
                    self.kill()
                    self.start()
                    return buf.decode("utf-8", "replace"), 1
                buf += chunk
                m = MARK.search(buf)
                if m:
                    out = buf[: m.start()].decode("utf-8", "replace")
                    return out, int(m.group(1))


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
            out, rc = rish.run(req.get("cmd", ""), req.get("timeout", 45))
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