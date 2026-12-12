#!/usr/bin/env bash
# setup-fleet.sh — run from the ssh-mcp server host (helius, always-on).
# Generates the key if missing, then pushes it to every node and runs
# setup-node.sh there over ssh.
#
# Usage:
#   ./setup-fleet.sh                 # all default hosts
#   ./setup-fleet.sh talos vox       # specific hosts
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
KEY="${SSH_MCP_KEY:-$HOME/.ssh/id_legion_mcp}"

if [ ! -f "$KEY" ]; then
  echo "generating $KEY"
  ssh-keygen -t ed25519 -f "$KEY" -C legion-mcp -N ''
fi

PUBKEY="$(cat "$KEY.pub")"

HOSTS=("$@")
if [ ${#HOSTS[@]} -eq 0 ]; then
  HOSTS=(janus vesta vox talos yggdrasil heimdall hephaestus orpheus lorica)
fi

for h in "${HOSTS[@]}"; do
  echo "==> $h"
  ssh "$h" 'sudo bash -s' -- "$PUBKEY" < "$SCRIPT_DIR/setup-node.sh"
done

echo "fleet setup complete. Verify with: ssh legion-mcp@<node> true  (via aliases: add User/IdentityFile to ~/.ssh/config)"
