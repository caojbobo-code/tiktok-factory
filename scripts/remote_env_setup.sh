#!/usr/bin/env bash
# Antigravity Remote Agent Cloud Sandbox Setup Script
# Run automatically via `/env-setup` or Remote Project Setup Script in antigravity.google.com
set -euo pipefail

echo "=== [TikTok Factory Remote Agent] Installing minimal cloud dependencies ==="
python3 -m pip install --upgrade pip --quiet
python3 -m pip install -r requirements-remote.txt --quiet

echo "=== [TikTok Factory Remote Agent] Verifying 100% offline RSI regression suite ==="
python3 -u -m unittest tests/test_rsi_regression_suite.py -v

echo "=== [TikTok Factory Remote Agent] Cloud sandbox ready! ==="
