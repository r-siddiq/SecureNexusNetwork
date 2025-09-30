#!/usr/bin/env python3
"""Docker-friendly certificate generator (adopted from oracle_vm_mininet_version/certificate_generation.py).
Writes CA + server certs into /certs.
"""
import os, subprocess, sys, shlex

OUT = os.environ.get("CERT_OUT", "/certs")
CN  = os.environ.get("SERVER_CN", "server")
DAYS = os.environ.get("DAYS", "365")

def run(cmd):
    print("+", cmd)
    subprocess.check_call(shlex.split(cmd))

def main():
    os.makedirs(OUT, exist_ok=True)
    os.chdir(OUT)
    # Minimal CA
    run("openssl genrsa -out ca.key 4096")
    run(f"openssl req -x509 -new -nodes -key ca.key -subj /CN=SecureNexus-CA -days {DAYS} -out ca.crt")
    # Server key + CSR
    run("openssl genrsa -out server.key 2048")
    # Subject allows either CN=server or provided CN (could be an IP or DNS)
    run(f"openssl req -new -key server.key -subj /CN={CN} -out server.csr")
    # Self-signed by our CA
    run(f"openssl x509 -req -in server.csr -CA ca.crt -CAkey ca.key -CAcreateserial -out server.crt -days {DAYS}")
    # Permissions
    os.chmod("server.key", 0o600)
    print("Generated:", os.listdir(OUT))

if __name__ == "__main__":
    main()
