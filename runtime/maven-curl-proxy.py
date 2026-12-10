#!/usr/bin/env python3
"""本机 HTTP 反代：Maven 只连 127.0.0.1，下载交给 curl。

iDempiere 构建要从阿里云拉 Maven 构件。Java 17 对 maven.aliyun.com 的 TLS
会随机在握手阶段被掐断，整次 mvn 因此失败。curl 访问同一地址是稳定的。
build-server.sh 在 mvn 之前启动本进程。本进程把请求原样转给阿里云，
网络失败时再试华为云。404 不换源，避免 Maven 探测可选构件时每次都打两遍。
"""
import os
import subprocess
import sys
import tempfile
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

UPSTREAMS = (
    "https://maven.aliyun.com",
    "https://repo.huaweicloud.com",
)


def fetch(url: str, body: Path):
    """用 curl 取一个文件。返回 HTTP 状态码；curl 自身失败时返回 0。"""
    proc = subprocess.run(
        [
            "curl",
            "-sS",
            "-L",
            "--retry",
            "5",
            "--retry-delay",
            "1",
            "--retry-all-errors",
            "--connect-timeout",
            "15",
            "--max-time",
            "300",
            "-o",
            str(body),
            "-w",
            "%{http_code}",
            url,
        ],
        capture_output=True,
        text=True,
    )
    if proc.returncode != 0:
        print(f"curl-fail {url} {proc.stderr.strip()}", flush=True)
        body.unlink(missing_ok=True)
        return 0
    code_text = (proc.stdout or "").strip()
    try:
        return int(code_text)
    except ValueError:
        return 0


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def do_GET(self):
        self._serve(with_body=True)

    def do_HEAD(self):
        self._serve(with_body=False)

    def _serve(self, with_body: bool):
        path = self.path.split("?", 1)[0]
        if path == "/health":
            self._reply(200, b"ok", with_body)
            return
        if ".." in path or not path.startswith("/repository/"):
            self._reply(400, b"bad path", with_body)
            return
        query = ""
        if "?" in self.path:
            query = "?" + self.path.split("?", 1)[1]
        fd, name = tempfile.mkstemp(prefix="mvnproxy-")
        os.close(fd)
        tmp = Path(name)
        try:
            status = 0
            used = ""
            for base in UPSTREAMS:
                status = fetch(base + path + query, tmp)
                used = base
                # 404 是仓库里本来就没有，换源只会把可选构件的探测拖慢。
                if status == 200 or status == 404:
                    break
            if status != 200:
                print(f"{status or 'ERR'} {path} via {used}", flush=True)
                self._reply(status or 502, b"upstream failed", with_body)
                return
            data = tmp.read_bytes() if with_body else b""
            length = tmp.stat().st_size
            self.send_response(200)
            self.send_header("Content-Type", "application/octet-stream")
            self.send_header("Content-Length", str(length if with_body else 0))
            self.send_header("Connection", "close")
            self.end_headers()
            if with_body:
                self.wfile.write(data)
            self.close_connection = True
        finally:
            tmp.unlink(missing_ok=True)

    def _reply(self, status: int, body: bytes, with_body: bool):
        payload = body if with_body else b""
        self.send_response(status)
        self.send_header("Content-Type", "text/plain")
        self.send_header("Content-Length", str(len(payload)))
        self.send_header("Connection", "close")
        self.end_headers()
        if with_body:
            self.wfile.write(payload)
        self.close_connection = True

    def log_message(self, fmt, *args):
        return


class Server(ThreadingHTTPServer):
    allow_reuse_address = True
    daemon_threads = True


def main():
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 18081
    server = Server(("127.0.0.1", port), Handler)
    print(f"maven-curl-proxy listening 127.0.0.1:{port}", flush=True)
    server.serve_forever()


if __name__ == "__main__":
    main()
