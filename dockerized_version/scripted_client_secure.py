import argparse
import ssl
import socket
import sys
import time
from pathlib import Path

def connect(server: str, port: int, cafile: str) -> ssl.SSLSocket:
    ctx = ssl.create_default_context(cafile=cafile)
    ctx.check_hostname = True
    # SNI must match SAN in the server cert (chat_server)
    sock = socket.create_connection((server, port), timeout=10)
    return ctx.wrap_socket(sock, server_hostname=server)

def run_script(
    server: str,
    port: int,
    cafile: str,
    script_path: str,
    name: str = "Client",
    delay: float = 0.15,
    retries: int = 10,
    retry_delay: float = 0.5,
) -> int:
    lines = [ln.rstrip("\n") for ln in Path(script_path).read_text(encoding="utf-8").splitlines()]
    attempt = 0

    while True:
        try:
            with connect(server, port, cafile) as s:
                s.settimeout(10)
                for i, msg in enumerate(lines):
                    wire = (msg + "\n").encode()

                    # Send (tolerate server closing first)
                    try:
                        s.sendall(wire)
                    except (BrokenPipeError, ssl.SSLZeroReturnError, ssl.SSLEOFError):
                        return 0  # server closed gracefully; treat as success

                    # Best-effort read; OK if empty/timeout
                    try:
                        _ = s.recv(4096)
                    except (ssl.SSLZeroReturnError, ssl.SSLEOFError, socket.timeout):
                        pass

                    time.sleep(delay)

                # Clean half-close and drain
                try:
                    s.shutdown(socket.SHUT_WR)
                except Exception:
                    pass
                try:
                    while s.recv(4096):
                        pass
                except Exception:
                    pass

                return 0  # success

        except KeyboardInterrupt:
            return 130  # conventional ctrl-c

        except Exception:
            # Connection/handshake/IO problem -> retry with backoff
            attempt += 1
            if attempt >= retries:
                return 1
            time.sleep(retry_delay)
            continue

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--server", required=True)
    ap.add_argument("--port", type=int, default=12000)
    ap.add_argument("--cafile", required=True)
    ap.add_argument("--name", default="Client")
    ap.add_argument("--script", required=True)
    ap.add_argument("--delay", type=float, default=0.15)
    ap.add_argument("--retries", type=int, default=10)
    ap.add_argument("--retry-delay", type=float, default=0.5)
    args = ap.parse_args()

    rc = run_script(
        server=args.server,
        port=args.port,
        cafile=args.cafile,
        script_path=args.script,
        name=args.name,
        delay=args.delay,
        retries=args.retries,
        retry_delay=args.retry_delay,
    )
    sys.exit(rc)

if __name__ == "__main__":
    main()