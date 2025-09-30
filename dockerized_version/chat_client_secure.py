import argparse, socket, ssl, sys, threading

def rx_loop(sock):
    try:
        while True:
            data = sock.recv(4096)
            if not data: break
            sys.stdout.write(data.decode(errors="replace"))
            sys.stdout.flush()
    except Exception:
        pass

def main():
    p = argparse.ArgumentParser()
    p.add_argument("--server", default="server")
    p.add_argument("--port", type=int, default=12000)
    p.add_argument("--cafile", required=True)
    args = p.parse_args()

    ctx = ssl.create_default_context(cafile=args.cafile)
    with socket.create_connection((args.server, args.port)) as raw:
        with ctx.wrap_socket(raw, server_hostname=args.server) as s:
            username = input("Enter username: ").strip() or "Client"
            s.sendall((username + "\n").encode())

            t = threading.Thread(target=rx_loop, args=(s,), daemon=True)
            t.start()

            for line in sys.stdin:
                s.sendall(line.rstrip().encode() + b"\n")
                if line.strip().lower() == "bye": break

if __name__ == "__main__":
    main()
