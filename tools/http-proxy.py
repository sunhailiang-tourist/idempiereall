import socket
import sys
import threading

sys.stdout.reconfigure(encoding="utf-8", errors="backslashreplace")

LISTEN = int(sys.argv[1])
TARGET = ("127.0.0.1", int(sys.argv[2]))


def handle(conn):
    req_line = "?"
    req_bytes = 0
    resp_bytes = 0
    err = ""
    try:
        conn.settimeout(300)
        head = b""
        while b"\r\n\r\n" not in head:
            chunk = conn.recv(65536)
            if not chunk:
                return
            head += chunk
            if len(head) > 262144:
                return
        split = head.index(b"\r\n\r\n") + 4
        req_head, body_rest = head[:split], head[split:]

        lines = req_head.split(b"\r\n")
        req_line = lines[0].decode("latin1", "replace")[:60]
        cl = 0
        for line in lines[1:]:
            if b":" not in line:
                continue
            k, v = line.split(b":", 1)
            if k.strip().lower() == b"content-length":
                try:
                    cl = int(v.strip())
                except ValueError:
                    pass

        out = lines[0] + b"\r\nConnection: close\r\n"
        for line in lines[1:]:
            if b":" not in line:
                continue
            k, v = line.split(b":", 1)
            if k.strip().lower() in (b"connection", b"proxy-connection", b"keep-alive", b"accept-encoding"):
                continue
            out += k + b": " + v.strip() + b"\r\n"
        out += b"Accept-Encoding: identity\r\n"
        out += b"\r\n"

        up = socket.create_connection(TARGET, timeout=30)
        up.settimeout(None)
        up.sendall(out)
        if body_rest:
            up.sendall(body_rest)
        req_bytes = len(body_rest)

        def pump(src, dst, tag):
            nonlocal err
            try:
                while True:
                    data = src.recv(65536)
                    if not data:
                        break
                    if tag == "up2br":
                        pass
                    dst.sendall(data)
            except OSError as e:
                err = f"{tag}:{e}"
            finally:
                try:
                    dst.shutdown(socket.SHUT_WR)
                except OSError:
                    pass

        first = {"data": b""}

        def pump_count(src, dst):
            nonlocal resp_bytes, err
            dump = None
            try:
                while True:
                    data = src.recv(65536)
                    if not data:
                        break
                    if not first["data"]:
                        first["data"] = data[:400]
                    resp_bytes += len(data)
                    dst.sendall(data)
                    if b"POST /webui/zkau" in req_head.split(b"\r\n")[0] and dump is None:
                        dump = open("downloads/langpack/zkau-dump.bin", "wb")
                    if dump:
                        dump.write(data)
            except OSError as e:
                err = f"up2br:{e}"
            finally:
                if dump:
                    dump.close()
                try:
                    dst.shutdown(socket.SHUT_WR)
                except OSError:
                    pass

        t = threading.Thread(target=pump, args=(conn, up, "br2up"), daemon=True)
        t.start()
        pump_count(up, conn)
        t.join(timeout=600)
    except OSError as e:
        err = f"outer:{e}"
    finally:
        try:
            conn.close()
        except OSError:
            pass
        if "zkau" in req_line and "GET" not in req_line:
            bh = first["data"].split(b"\r\n\r\n", 1)
            body_head = bh[1][:160].decode("utf-8", "backslashreplace") if len(bh) > 1 else ""
            print(f"POST-zkau req_body={req_bytes} resp={resp_bytes}B err={err!r} head={bh[0].decode('latin1','replace')[:200]!r} body_head={body_head!r}", flush=True)
        else:
            print(f"REQ {req_line if ' ' not in req_line else req_line.split(' ')[1][:40]} resp={resp_bytes}B err={err!r}", flush=True)


srv = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
srv.bind(("127.0.0.1", LISTEN))
srv.listen(128)
print(f"proxy {LISTEN} -> {TARGET[1]} (instrumented)", flush=True)
while True:
    conn, _ = srv.accept()
    threading.Thread(target=handle, args=(conn,), daemon=True).start()
