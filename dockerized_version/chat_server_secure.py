import argparse
import logging
import socket
import ssl
import threading
from dataclasses import dataclass

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

PROBE_EXCS = (
    ssl.SSLZeroReturnError,  # clean TLS close_notify
    ssl.SSLEOFError,         # abrupt TLS EOF
    BrokenPipeError,
    ConnectionResetError,
)

@dataclass
class ServerState:
    lock: threading.Lock
    active_clients: int
    any_client_seen: bool
    shutdown_when_idle: bool
    shutdown_event: threading.Event

def handle_client(conn: ssl.SSLSocket, addr, state: ServerState):
    peer = f"{addr}"
    promoted = False  # becomes True after we receive a non-empty line
    try:
        with conn:
            buf = b""
            conn.settimeout(60)
            while True:
                try:
                    data = conn.recv(4096)
                except PROBE_EXCS:
                    if not promoted:
                        logger.debug("Probe from %s ended before data", peer)
                        return
                    logger.info("Client %s closed during recv", peer)
                    break
                except TimeoutError:
                    if not promoted:
                        logger.debug("Idle probe timeout from %s", peer)
                    else:
                        logger.info("Idle timeout from %s", peer)
                    break

                if not data:
                    if not promoted:
                        logger.debug("Probe from %s closed without sending data", peer)
                        return
                    logger.info("Client %s closed connection", peer)
                    break

                buf += data
                while b"\n" in buf:
                    line, buf = buf.split(b"\n", 1)
                    msg = line.decode(errors="replace").strip()
                    if not msg:
                        continue  # ignore blank lines (probes often send nothing)
                    if not promoted:
                        with state.lock:
                            state.active_clients += 1
                            state.any_client_seen = True
                        logger.info("Client connected from %s", peer)
                        promoted = True

                    logger.info("Received message from Client: %s", msg)

                    # Echo
                    try:
                        conn.sendall((f"server: got '{msg}'\n").encode())
                    except PROBE_EXCS:
                        logger.info("Client %s closed during send", peer)
                        return
                    except OSError as e:
                        logger.info("Client %s OSError during send: %s", peer, e)
                        return

                    # polite goodbye
                    if msg.lower().startswith("bye"):
                        try:
                            conn.sendall(b"server: goodbye\n")
                        except Exception:
                            pass
                        try:
                            conn.shutdown(socket.SHUT_RDWR)
                        except Exception:
                            pass
                        logger.info("Client disconnected.")
                        return

    except PROBE_EXCS:
        if promoted:
            logger.info("TLS EOF/disconnect from %s", peer)
        else:
            logger.debug("TLS EOF/disconnect (probe) from %s", peer)
    except Exception as e:
        logger.error("Handler error for %s: %s", peer, e)
    finally:
        if promoted:
            with state.lock:
                state.active_clients -= 1
                remaining = state.active_clients
            if state.shutdown_when_idle and remaining == 0:
                logger.info("No active clients remain; initiating shutdown.")
                state.shutdown_event.set()

def serve(host, port, certfile, keyfile, cafile, shutdown_when_idle):
    ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    ctx.minimum_version = ssl.TLSVersion.TLSv1_2
    ctx.load_cert_chain(certfile=certfile, keyfile=keyfile)
    ctx.verify_mode = ssl.CERT_NONE  # server-auth only

    state = ServerState(
        lock=threading.Lock(),
        active_clients=0,
        any_client_seen=False,
        shutdown_when_idle=shutdown_when_idle,
        shutdown_event=threading.Event(),
    )

    bindsock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    bindsock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    bindsock.bind((host, port))
    bindsock.listen(64)
    bindsock.settimeout(1.0)  # periodic check for shutdown_event
    logger.info("The server is ready to receive on port %d", port)

    try:
        while not state.shutdown_event.is_set():
            try:
                raw_conn, addr = bindsock.accept()
            except TimeoutError:
                continue
            except OSError:
                break

            try:
                raw_conn.settimeout(5)
                conn = ctx.wrap_socket(raw_conn, server_side=True)
                conn.settimeout(60)
            except Exception as e:
                try:
                    raw_conn.close()
                finally:
                    logger.debug("TLS handshake failed from %s: %s", addr, e)
                continue

            t = threading.Thread(target=handle_client, args=(conn, addr, state), daemon=True)
            t.start()
    finally:
        bindsock.close()
        logger.info("Server shutdown complete.")

def main():
    p = argparse.ArgumentParser()
    p.add_argument("--host", default="0.0.0.0")
    p.add_argument("--port", type=int, default=12000)
    p.add_argument("--certfile", required=True)
    p.add_argument("--keyfile", required=True)
    p.add_argument("--cafile", required=True)
    p.add_argument("--shutdown-when-idle", action="store_true",
                   help="Exit when no active application clients remain (ignores healthchecks)")
    args = p.parse_args()
    serve(args.host, args.port, args.certfile, args.keyfile, args.cafile, args.shutdown_when_idle)

if __name__ == "__main__":
    main()
