# WISHWAS – Wearable Intelligent System for Human Communication and Assistive Speech

WISHWAS is a wearable assistive communication prototype combining flex-sensor gesture input and voice input. An ESP32 reads the glove sensors and handles the microphone, display and speaker interfaces. A Raspberry Pi 4B runs the central application, including Whisper.cpp speech recognition, local text processing through Ollama/Qwen, and Piper text-to-speech. The ESP32 and Raspberry Pi communicate wirelessly over WebSockets.

> **Repository status:** Initial project package. Hardware files and the current ESP32/Raspberry Pi code are included. Review the configuration paths, pin assignments, vocabulary files and measured results against your exact final prototype before publishing a release. Wi-Fi credentials have deliberately been replaced with placeholders.

## Features
- Five flex-sensor inputs mapped to a 5×5 character-selection scheme.
- ESP32-to-Raspberry Pi wireless communication using WebSockets.
- Voice input and speech recognition using Whisper.cpp.
- Local language processing using Ollama with `qwen:0.5b`.
- Speech output using Piper TTS.
- TFT visual feedback, speaker output, vocabulary correction, shortcuts and emergency messages.

## System architecture
1. Flex sensors are read by the ESP32 and interpreted as gesture inputs.
2. The ESP32 sends gesture events to the Raspberry Pi over Wi-Fi/WebSockets.
3. The Raspberry Pi processes the input, constructs text and performs local language processing.
4. Voice input is transcribed using Whisper.cpp.
5. Piper generates speech; audio is streamed back to the ESP32 for playback.

## Repository layout
- `firmware/esp32/` – ESP32 Arduino firmware.
- `software/raspberry_pi/` – Raspberry Pi server and vocabulary CSV files.
- `hardware/kicad/` – KiCad schematic, PCB and project files.
- `docs/` – setup and system documentation.
- `media/` – add prototype photographs and demonstration links.
- `results/` – add only experimentally measured results.
- `models/` – model setup notes; large model binaries are not included.

## Hardware
The current design uses an ESP32, Raspberry Pi 4B (4 GB), five flex sensors, INMP441 microphone, MAX98357A I2S amplifier, TFT display and battery/power-management circuitry. Confirm the exact ADC arrangement and component list against the final assembled revision before fabrication.

## Software requirements
- Raspberry Pi OS and Python 3
- `websockets` and `requests` Python packages
- Whisper.cpp and the `ggml-tiny.en.bin` model
- Piper and a compatible voice model (the current configuration references `en_US-lessac-medium`)
- Ollama with the `qwen:0.5b` model
- Arduino IDE and the ESP32 board package
- ESP32 libraries used by the sketch: `WebSocketsClient`, `Adafruit GFX Library`, and `Adafruit ST7735 and ST7789 Library` (plus the ESP32 core I2S support)

## Setup
1. Install Whisper.cpp, download the required Whisper model, and install Piper with its voice model on the Raspberry Pi.
2. Install Ollama and pull the configured model: `ollama pull qwen:0.5b`.
3. Install Python dependencies: `python3 -m pip install websockets requests`.
4. Open `software/raspberry_pi/wishwas_server.py` and update the Whisper executable/model paths, Piper model/config paths, and vocabulary paths for your Raspberry Pi.
5. Open `firmware/esp32/WISHWAS_ESP32.ino` and replace `YOUR_WIFI_PASSWORD` with the password of the Wi-Fi network hosted by the Raspberry Pi. Keep credentials private; do not commit real passwords.
6. Confirm the ESP32 WebSocket host/IP and the Raspberry Pi network configuration match. The current code expects the Pi at `10.42.0.1` on port `8765`; change both sides if your network differs.
7. Upload the ESP32 sketch, then start the Raspberry Pi server with `python3 software/raspberry_pi/wishwas_server.py`.

## Important configuration notes
- The code is provided as the current working baseline, not as a universal plug-and-play installer. Local paths and network configuration must be set for the target Pi.
- Do not upload Wi-Fi passwords, API keys, private recordings or personal data.
- Do not commit large Whisper/Piper model binaries. Provide official download instructions instead.
- Verify pin assignments against the actual PCB and wiring before powering the hardware.

## Results and validation
Add test methodology and measured values in `results/`. Do not claim accuracy, latency, gesture count or reliability unless supported by recorded experiments.

## Contributions and citation
If you use or adapt this project, please acknowledge the WISHWAS project and cite any associated publication once it is available. Add the final author/contributor details and publication citation here.

## License
No license has been selected yet. Until a license is added, reuse and redistribution are not automatically permitted. Choose a license before making the repository public.
