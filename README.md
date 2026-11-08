# dominus-tools

Small toolkit for running a self-hosted open-source game server fleet.
Everything here solves a problem that actually came up while running the
[dominus](https://github.com/ZachrielForever/legion) game server host —
no frameworks, no dependencies, just tools that earn their keep.

| Tool | Language | Purpose |
| --- | --- | --- |
| `gen-q3a-rotation.sh` | bash | Generate a full randomized map rotation (with gametype classification) from installed pk3 archives |
| `lvl-survey.sh` | bash | Metadata-only census of LvL map database — build a CSV catalog with sizes and totals, no downloads |
| `steam-pull` | bash/podman | Fetch Steam app files into a depot via containerized steamcmd |
| `et-rcon.py` | python | Minimal UDP RCON client for idTech servers |

## Usage

Each tool is self-documenting at the top of the file. Environment variables:

```bash
RCON_HOST, RCON_PORT, RCON_PASSWORD   # et-rcon.py
