# Raspberry Pi software

`wishwas_server.py` is the central WebSocket server and processing application. Before running it, update the local paths at the top of the file for Whisper.cpp, its model, Piper, and the vocabulary CSV files. Install Python dependencies with `python3 -m pip install websockets requests`. Ensure Ollama is running and `qwen:0.5b` is available.

Run from the repository root: `python3 software/raspberry_pi/wishwas_server.py`.
