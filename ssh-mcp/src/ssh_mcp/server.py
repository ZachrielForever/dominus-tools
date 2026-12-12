"""ssh-mcp: MCP server exposing SSH access to the legion tailnet nodes.

- Hosts are the aliases in ~/.ssh/config, resolved with paramiko.
- Every tool call is appended to an audit log (JSONL).
- Optional policy: [policy] blocked_patterns regexes, [server] allowed_hosts.
- Transports: stdio (local Vibe CLI/desktop) or streamable-http (Vibe Work,
  intended to sit behind `tailscale serve`, never public). When SSH_MCP_TOKEN
  is set, the HTTP transport requires `Authorization: Bearer <token>`.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import time
import tomllib
from pathlib import Path

import paramiko
from mcp.server.fastmcp import FastMCP

DEFAULT_CONFIG_PATH = Path.home() / ".config" / "ssh-mcp" / "config.toml"
SSH_CONFIG_PATH = Path(os.environ.get("SSH_MCP_SSH_CONFIG", Path.home() / ".ssh" / "config"))
AUDIT_PATH = Path(
    os.environ.get("SSH_MCP_AUDIT", Path.home() / ".local" / "share" / "ssh-mcp" / "audit.jsonl")
)


def load_config() -> dict:
    path = Path(os.environ.get("SSH_MCP_CONFIG", DEFAULT_CONFIG_PATH))
    if path.exists():
        with path.open("rb") as fh:
            return tomllib.load(fh)
    return {}


CONFIG = load_config()
SERVER_CFG = CONFIG.get("server", {})
POLICY = CONFIG.get("policy", {})
ALLOWED_HOSTS = SERVER_CFG.get("allowed_hosts") or None
BLOCKED_PATTERNS = [re.compile(p) for p in POLICY.get("blocked_patterns", [])]

mcp = FastMCP("ssh-mcp")


def audit(event: str, **fields: object) -> None:
    AUDIT_PATH.parent.mkdir(parents=True, exist_ok=True)
    with AUDIT_PATH.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps({"ts": round(time.time(), 3), "event": event, **fields}) + "\n")


def ssh_hosts() -> dict[str, dict]:
    cfg = paramiko.SSHConfig()
    with SSH_CONFIG_PATH.open(encoding="utf-8") as fh:
        cfg.parse(fh)
    return {alias: cfg.lookup(alias) for alias in cfg.get_hostnames() if alias != "*"}


def connect(host: str) -> paramiko.SSHClient:
    hosts = ssh_hosts()
    if host not in hosts:
        raise ValueError(f"unknown host alias {host!r}; known aliases: {', '.join(sorted(hosts))}")
    if ALLOWED_HOSTS is not None and host not in ALLOWED_HOSTS:
        raise ValueError(f"host {host!r} is not in server.allowed_hosts")
    info = hosts[host]
    client = paramiko.SSHClient()
    client.load_system_host_keys()
    client.load_host_keys(Path.home() / ".ssh" / "known_hosts")
    client.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    identity = info.get("identityfile")
    client.connect(
        hostname=info.get("hostname", host),
        port=int(info.get("port", 22)),
        username=info.get("user") or os.environ.get("USER"),
        key_filename=identity[0] if identity else None,
        look_for_keys=True,
        timeout=15,
    )
    return client


def check_policy(command: str) -> None:
    for pat in BLOCKED_PATTERNS:
        if pat.search(command):
            audit("blocked", command=command, pattern=pat.pattern)
            raise ValueError(f"command rejected by policy pattern {pat.pattern!r}")


def _ensure_parent(sftp, path: str) -> None:
    parent = str(Path(path).parent)
    if parent in ("/", ""):
        return
    try:
        sftp.stat(parent)
    except FileNotFoundError:
        _ensure_parent(sftp, parent)
        sftp.mkdir(parent)


@mcp.tool()
def list_hosts() -> list[str]:
    """List the SSH host aliases available from ~/.ssh/config (tailnet nodes)."""
    audit("list_hosts")
    return sorted(ssh_hosts())


@mcp.tool()
def exec(host: str, command: str, timeout: int = 120) -> dict:
    """Run a shell command on a tailnet node. Returns exit_code, stdout, stderr."""
    check_policy(command)
    audit("exec", host=host, command=command)
    client = connect(host)
    try:
        _, stdout, stderr = client.exec_command(command, timeout=timeout)
        return {
            "host": host,
            "exit_code": stdout.channel.recv_exit_status(),
            "stdout": stdout.read().decode("utf-8", errors="replace"),
            "stderr": stderr.read().decode("utf-8", errors="replace"),
        }
    finally:
        client.close()


@mcp.tool()
def read_file(host: str, path: str) -> str:
    """Read a text file from a tailnet node via SFTP."""
    audit("read_file", host=host, path=path)
    client = connect(host)
    try:
        with client.open_sftp() as sftp:
            with sftp.open(path, "r") as fh:
                return fh.read().decode("utf-8", errors="replace")
    finally:
        client.close()


@mcp.tool()
def write_file(host: str, path: str, content: str) -> dict:
    """Write a text file on a tailnet node via SFTP (creates parent dirs)."""
    audit("write_file", host=host, path=path, bytes=len(content.encode("utf-8")))
    client = connect(host)
    try:
        with client.open_sftp() as sftp:
            _ensure_parent(sftp, path)
            with sftp.open(path, "w") as fh:
                fh.write(content)
            return {"host": host, "path": path, "bytes": len(content.encode("utf-8"))}
    finally:
        client.close()


def main() -> None:
    parser = argparse.ArgumentParser(description="ssh-mcp server")
    parser.add_argument("--transport", choices=["stdio", "http"], default="stdio")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8787)
    args = parser.parse_args()

    if args.transport == "http":
        import uvicorn
        from starlette.middleware.base import BaseHTTPMiddleware
        from starlette.responses import JSONResponse

        token = os.environ.get("SSH_MCP_TOKEN")

        class BearerAuth(BaseHTTPMiddleware):
            async def dispatch(self, request, call_next):
                if token and request.headers.get("authorization") != f"Bearer {token}":
                    return JSONResponse({"error": "unauthorized"}, status_code=401)
                return await call_next(request)

        app = mcp.streamable_http_app()
        if token:
            app.add_middleware(BearerAuth)
        audit("http_listen", host=args.host, port=args.port, bearer_auth=bool(token))
        uvicorn.run(app, host=args.host, port=args.port)
    else:
        audit("stdio_start")
        mcp.run(transport="stdio")


if __name__ == "__main__":
    main()
