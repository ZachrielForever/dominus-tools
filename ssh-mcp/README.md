# ssh-mcp

Custom MCP server that gives Vibe SSH access to the legion tailnet nodes.
Inspired by [tufantunc/ssh-mcp](https://github.com/tufantunc/ssh-mcp) and
[classfang/ssh-mcp-server](https://github.com/classfang/ssh-mcp-server), but
written lean for the fleet: hosts come from `~/.ssh/config`, every call is
audit-logged, and an optional policy blocklist can gate commands.

## Tools

| Tool | Purpose |
| ---- | ------- |
| `list_hosts` | SSH aliases from `~/.ssh/config` (the tailnet nodes) |
| `exec(host, command, timeout)` | run a shell command, returns exit code/stdout/stderr |
| `read_file(host, path)` | read a file via SFTP |
| `write_file(host, path, content)` | write a file via SFTP |

## Install

```bash
pip install -e ./ssh-mcp   # or: pipx run --spec ./ssh-mcp ssh-mcp
```

## Node setup (once per node) — scripted

From the server host (helius), with ssh access to every node as your normal
sudo-capable user:

```bash
./scripts/setup-fleet.sh                 # all default hosts
./scripts/setup-fleet.sh talos vox      # just some
```

`setup-fleet.sh` generates `~/.ssh/id_legion_mcp` if missing, then for each
host runs `setup-node.sh` over ssh, which creates the `legion-mcp` user,
installs the pubkey, and writes a command-specific sudoers drop-in
(`/etc/sudoers.d/legion-mcp`, validated with `visudo -c`). Never
`NOPASSWD: ALL`. For the aegis MacBook, see the note inside `setup-node.sh`
(`sysadminctl -addUser` instead of `useradd`).

Manual equivalent, if you prefer:

```bash
ssh-keygen -t ed25519 -f ~/.ssh/id_legion_mcp -C legion-mcp
ssh <node> 'sudo bash -s' -- "$(cat ~/.ssh/id_legion_mcp.pub)" < scripts/setup-node.sh
```

`~/.ssh/config` on the server host:

```
Host janus vesta vox talos yggdrasil heimdall hephaestus orpheus lorica
    User legion-mcp
    IdentityFile ~/.ssh/id_legion_mcp
# HostName entries point at tailnet IPs (100.x.y.z) if aliases aren't resolvable
```

## Run: stdio (Vibe CLI / desktop, local)

```bash
ssh-mcp                      # stdio transport, for vibe mcp add ... --transport stdio
```

Vibe config (`~/.config/vibe/config.json` or via `vibe mcp add`):

```json
{
  "mcpServers": {
    "ssh-mcp": {
      "type": "stdio",
      "command": "ssh-mcp",
      "args": []
    }
  }
}
```

## Run: HTTP for Vibe Work (behind tailscale serve, tailnet-only)

```bash
export SSH_MCP_TOKEN="$(openssl rand -hex 32)"   # bearer auth on HTTP transport
ssh-mcp --transport http --host 127.0.0.1 --port 8787
# expose tailnet-only with a valid cert (never Funnel/public):
tailscale serve --bg --https=443 --set-path=/mcp http://127.0.0.1:8787
```

Then in Studio/Vibe Work: Connectors -> + Add Connector -> Custom MCP Connector,
server URL `https://<host>.<tailnet>.ts.net/mcp`, auth header
`Authorization: Bearer $SSH_MCP_TOKEN`.

## Policy (optional)

`~/.config/ssh-mcp/config.toml` — see `config.example.toml`.
`[policy] blocked_patterns` is a list of regexes rejected before execution;
empty means full access. `[server] allowed_hosts` can restrict the alias list.

## Audit log

Every tool call appends a JSONL line to
`~/.local/share/ssh-mcp/audit.jsonl` (override with `SSH_MCP_AUDIT`).

## Vibe-side guardrails

Even with full access server-side, keep the connector's write functions
(exec, write_file) on manual approval in Connectors -> Functions, and
pre-authorize only list_hosts / read_file.

## Limitations (v1)

- Untested against live nodes at authoring time; smoke-test locally first.
- write_file creates parent dirs recursively, but SFTP write semantics mean
  writing over an existing file replaces it in place.
