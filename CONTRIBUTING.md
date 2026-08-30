# Contributing to Waybar News Daemon

Thank you for your interest in contributing! We welcome contributions from developers of all skill levels.

---

## 🚀 Good First Issues & Cool Community Ideas

We have curated a list of open tasks for new and experienced contributors:

### 1. 🟢 `[GOOD FIRST ISSUE]` Interactive TUI Feed Manager CLI
- **Description**: Build a terminal UI tool (`python3 -m waybar_news.cli add-feed <url>`) to easily add, remove, or test RSS feeds in `sources.json`.
- **Labels**: `good first issue`, `enhancement`, `cli`

### 2. 🟢 `[GOOD FIRST ISSUE]` Configurable Headline Truncation Length
- **Description**: Add a setting in `config.json` (`headline_max_chars: 45`) so users on smaller monitor resolutions can customize max headline length in Waybar.
- **Labels**: `good first issue`, `configuration`

### 3. 🔵 GTK Popover / Rofi Full Article Reader
- **Description**: Add a `--read-full` option that spawns a lightweight GTK popover window or `rofi` / `fuzzel` menu displaying the full multi-paragraph article narrative without opening a web browser.
- **Labels**: `feature`, `wayland`, `gtk`

### 4. 🔵 Local Offline Vector Embeddings with `sqlite-vec`
- **Description**: Extend `src/vector_dedupe.py` to optionally use `sqlite-vec` or `fastembed` for fast dense vector embeddings during deduplication.
- **Labels**: `feature`, `vector-search`, `python`

### 5. 🔵 Text-to-Speech (TTS) Voice News Digest
- **Description**: Implement a `--read-aloud` flag that uses local offline TTS (`piper-tts` or `gTTS`) to read breaking news stories aloud on user keypress.
- **Labels**: `feature`, `audio`, `accessibility`

---

## 🛠️ Development Setup

1. **Clone the repository**:
   ```bash
   git clone https://github.com/your-username/waybar-news-daemon.git
   cd waybar-news-daemon
   ```

2. **Configure local environment**:
   ```bash
   cp .env.example ~/.config/waybar-news-daemon/.env
   cp config.example.json ~/.config/waybar-news-daemon/sources.json
   ```

3. **Run tests**:
   ```bash
   python3 src/news_fetcher.py
   python3 src/news_processor.py
   scripts/waybar_news.sh
   ```

---

## 📜 Code of Conduct & License
This project is licensed under the [GNU General Public License v3.0](LICENSE). By contributing, you agree that your code will be released under GPL-3.0.
