#!/usr/bin/env python3
"""One QEMU guestfwd session to the configured HTTP proxy, restricted to Tailscale."""
import os
import socket
import sys
import threading
from urllib.parse import urlsplit

proxy = urlsplit(os.environ["HTTPS_PROXY"])
if proxy.scheme != "http" or proxy.username or not proxy.hostname or not proxy.port:
    sys.exit(2)
expected = b"CONNECT controlplane.tailscale.com:443 HTTP/1.1\r\n"
received = bytearray()
while len(received) < 4096 and not received.endswith(b"\r\n\r\n"):
    part = os.read(0, 1)
    if not part:
        sys.exit(3)
    received.extend(part)
if (not received.startswith(expected)
        or not received.endswith(b"\r\n\r\n")
        or b"\r\nHost: controlplane.tailscale.com:443\r\n" not in received):
    sys.exit(3)


def send(sock):
    try:
        while chunk := os.read(0, 16384):
            sock.sendall(chunk)
        sock.shutdown(socket.SHUT_WR)
    except OSError:
        return


with socket.create_connection((proxy.hostname, proxy.port), 40) as s:
    s.sendall(received)
    threading.Thread(target=send, args=(s,), daemon=True).start()
    while data := s.recv(16384):
        sys.stdout.buffer.write(data)
        sys.stdout.buffer.flush()
