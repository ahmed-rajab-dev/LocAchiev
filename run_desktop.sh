#!/usr/bin/env bash
# LocAchievs Desktop launcher (Linux/macOS)
set -e
cd "$(dirname "$0")"
exec python3 main.py "$@"
