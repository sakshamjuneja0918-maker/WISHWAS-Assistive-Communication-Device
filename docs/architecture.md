# System architecture

**Input:** five flex sensors on the glove and an INMP441 microphone.

**Edge controller:** ESP32 performs sensor acquisition, gesture event handling, microphone capture, TFT updates and speaker playback.

**Wireless link:** Wi-Fi with WebSockets between ESP32 and Raspberry Pi.

**Processing unit:** Raspberry Pi 4B runs the Python server, Whisper.cpp for speech-to-text, Ollama/Qwen for local text processing, vocabulary/shortcut logic and Piper for text-to-speech.

**Output:** text feedback on the TFT and speech through the MAX98357A amplifier and speaker.
