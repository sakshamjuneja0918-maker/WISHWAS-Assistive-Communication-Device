# Model setup

- Speech recognition: Whisper.cpp with `ggml-tiny.en.bin`. Install/download separately; do not commit model binaries.
- Text processing: Ollama with `qwen:0.5b` (`ollama pull qwen:0.5b`).
- Speech synthesis: Piper with the `en_US-lessac-medium` voice and matching JSON configuration. Obtain model files from their official distribution sources and follow their licenses.
