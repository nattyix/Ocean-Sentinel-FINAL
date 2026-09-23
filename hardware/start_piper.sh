#!/bin/bash
# Start the Piper TTS server for Ocean Sentinel
# Run this BEFORE starting the frontend dev server

export LD_LIBRARY_PATH="$HOME/.local/lib:${LD_LIBRARY_PATH}"
exec python3 "$(dirname "$0")/piper_server.py"
