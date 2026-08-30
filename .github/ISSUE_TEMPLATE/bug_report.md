---
name: Bug report
about: Create a report to help us improve Waybar News Daemon
title: '[BUG] '
labels: 'bug'
assignees: ''
---

**Describe the bug**
A clear and concise description of what the bug is.

**To Reproduce**
Steps to reproduce the behavior:
1. Fetch feeds using `python3 src/news_fetcher.py`
2. Run processor `python3 src/news_processor.py`
3. Execute `scripts/waybar_news.sh`

**Expected behavior**
A clear description of what you expected to happen.

**Screenshots / Logs**
If applicable, attach logs from `journalctl --user-unit=waybar-news-daemon.service` or terminal output.

**Environment (please complete the following information):**
 - OS: [e.g. Fedora, Arch Linux, Ubuntu]
 - Compositor: [e.g. Hyprland, Sway, Niri]
 - Waybar Version: [e.g. 0.10.0]
