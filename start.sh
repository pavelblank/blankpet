#!/bin/bash
# BLANKPET — Portable AI Companion Launcher (Unix/Mac)
cd "$(dirname "$0")"

echo ""
echo "  ╔══════════════════════════════════════╗"
echo "  ║      ✦  B L A N K P E T  1.0  ✦      ║"
echo "  ║   Your Portable AI Companion          ║"
echo "  ╚══════════════════════════════════════╝"
echo ""

# Check Python
if ! command -v python3 &> /dev/null; then
    echo "[!] Python3 not found!"
    exit 1
fi

# Setup venv if needed
if [ ! -d "venv" ]; then
    echo "[*] Creating virtual environment..."
    python3 -m venv venv
    source venv/bin/activate
    echo "[*] Installing requirements..."
    pip install -r requirements.txt
else
    source venv/bin/activate
fi

echo "[*] Starting BLANKPET..."
echo ""
echo "  API:      http://127.0.0.1:8010"
echo "  Admin:    http://127.0.0.1:8010/admin"
echo "  Desktop:  http://127.0.0.1:8010/desktop"
echo ""

python3 main.py "$@"
