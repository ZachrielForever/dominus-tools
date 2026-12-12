#!/usr/bin/env bash
# setup-node.sh — run ON each tailnet node as root. Creates the legion-mcp
# user, installs the server's pubkey, and drops in a command-specific sudoers
# file (never NOPASSWD: ALL).
#
# Usage (from the server host, e.g. helius):
#   ssh <node> 'sudo bash -s' -- "$(cat ~/.ssh/id_legion_mcp.pub)" < setup-node.sh
#
# Note: this script targets Linux nodes (useradd/apt-style). For the aegis
# MacBook, create the user with sysadminctl instead:
#   sysadminctl -addUser legion-mcp -shell /bin/bash
# then install the key into /Users/legion-mcp/.ssh/authorized_keys the same way.
set -euo pipefail

PUBKEY="${1:?usage: setup-node.sh '<ssh-ed25519 AAAA... legion-mcp>'}"
MCP_USER="legion-mcp"

if [ "$(id -u)" -ne 0 ]; then
  echo "error: run as root (pipe through: ssh <node> 'sudo bash -s' -- \"\$PUBKEY\" < setup-node.sh)" >&2
  exit 1
fi

if id "$MCP_USER" &>/dev/null; then
  echo "user $MCP_USER already exists, refreshing key"
else
  useradd -m -s /bin/bash "$MCP_USER"
fi

install -d -m 700 -o "$MCP_USER" -g "$MCP_USER" "/home/$MCP_USER/.ssh"
printf '%s\n' "$PUBKEY" > "/home/$MCP_USER/.ssh/authorized_keys"
chown "$MCP_USER:$MCP_USER" "/home/$MCP_USER/.ssh/authorized_keys"
chmod 600 "/home/$MCP_USER/.ssh/authorized_keys"

# Command-specific passwordless sudo. Extend the list as the fleet needs it;
# do NOT replace with "legion-mcp ALL=(ALL) NOPASSWD: ALL".
cat > /etc/sudoers.d/legion-mcp <<'EOF'
# legion-mcp: passwordless only for these binaries, full sudo otherwise requires a password
legion-mcp ALL=(ALL) NOPASSWD: /usr/bin/systemctl, /usr/bin/journalctl, /usr/bin/apt, /usr/bin/dnf, /usr/bin/pacman, /usr/bin/zypper, /usr/bin/tailscale, /usr/bin/docker, /usr/bin/podman, /usr/bin/nmcli
EOF
chmod 440 /etc/sudoers.d/legion-mcp
visudo -c -f /etc/sudoers.d/legion-mcp

echo "done: $MCP_USER on $(hostname) accepts the legion-mcp key"
