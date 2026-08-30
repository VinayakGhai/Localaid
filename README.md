# Waybar News Daemon

![Logo](assets/logo.svg)

A **privacy‑first**, open‑source news aggregator that runs as a Waybar module. It continuously fetches RSS feeds, resolves locations (restricted to a user‑defined district/city), and displays concise headlines directly in Waybar. The daemon is fully configurable, runs on system boot via `systemd`, and stores data in an anonymized SQLite database under `~/.config/waybar-news-daemon/`.

---

## Features
- **Zero‑exposure**: All API keys are stored in a `.env.example` template – never committed.
- **Location‑guarded**: Only news for the configured district (e.g., *Chamba, Himachal Pradesh*) are shown. All other locations are filtered out.
- **Waybar integration**: JSON output consumable by Waybar, with custom CSS styling.
- **Systemd service**: Starts automatically on boot and restarts on failure.
- **Extensible**: Pluggable feed list, future GTK pop‑over reader, TTS, and local embeddings.

---

## Quick Start
```bash
# Clone the repository
git clone https://github.com/yourusername/waybar-news-daemon.git
cd waybar-news-daemon

# Create a private .env file from the example and fill in your API keys
cp .env.example .env
# edit .env with your keys (do NOT commit this file!)

# Install dependencies (Python 3.10+ required)
python -m pip install -r requirements.txt

# Run the daemon manually (for testing)
python daemon.py
```

## Systemd Integration
```bash
# Copy the service file
sudo cp systemd/waybar-news-daemon.service /etc/systemd/system/
# Reload systemd and enable/start the service
sudo systemctl daemon-reload
sudo systemctl enable --now waybar-news-daemon.service
```
The service will now start on every boot and keep the Waybar module alive.

---

## Configuration
All configuration lives in `~/.config/waybar-news-daemon/`:
- `config.yaml` – feed URLs, polling interval, district filter, UI options.
- `.env` – private API keys (not version‑controlled).

See `config.example.yaml` for a template.

---

## Contributing
Please read **[CONTRIBUTING.md](CONTRIBUTING.md)** for guidelines on how to get started, coding standards, and the process for submitting pull requests.

---

## License
Distributed under the **GNU GPLv3** – see `LICENSE` for details.

---

## Community
- GitHub Discussions: *link placeholder*
- Issue tracker: use the templates under `.github/ISSUE_TEMPLATE/`.

---

## Acknowledgements
Built with love for the Wayland community, using Python, SQLite, and the Waybar ecosystem.
