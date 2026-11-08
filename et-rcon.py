#!/usr/bin/env python3
"""Minimal UDP RCON client for idTech servers."""
import os
import socket
import sys

HOST = os.environ.get("RCON_HOST", "127.0.0.1")
PORT = int(os.environ.get("RCON_PORT", 27960))
PASSWORD = os.environ.get("RCON_PASSWORD")

if len(sys.argv) < 2:
    print("usage: et-rcon.py <command>")
    sys.exit(1)
if not PASSWORD:
    sys.exit("RCON_PASSWORD not set — refusing to fall back to a default")

cmd = " ".join(sys.argv[1:])
s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
s.settimeout(3)
s.sendto(b"\xff\xff\xff\xffrcon " + PASSWORD.encode() + b" " + cmd.encode(), (HOST, PORT))
try:
    print(s.recv(4096).decode(errors="replace"))
except socket.timeout:
    print("no response")
