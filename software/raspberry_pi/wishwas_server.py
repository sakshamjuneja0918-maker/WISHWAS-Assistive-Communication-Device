import asyncio
import csv
import difflib
import os
import subprocess
import tempfile
import threading
import time
import array
import wave
import websockets
import requests

HOST = "0.0.0.0"
PORT = 8765

WHISPER = "/path/to/whisper.cpp/build/bin/whisper-cli"
WHISPER_MODEL = "/path/to/whisper.cpp/models/ggml-tiny.en.bin"

PIPER = "piper"
PIPER_MODEL = "/path/to/en_US-lessac-medium.onnx"
PIPER_CONFIG = "/path/to/en_US-lessac-medium.onnx.json"

OLLAMA_URL = "http://localhost:11434/api/generate"
OLLAMA_MODEL = "qwen:0.5b"
OLLAMA_TIMEOUT = 5
SPEAKER_SAMPLE_RATE = 22050
SPEAKER_CHANNELS = 1
SPEAKER_CHUNK_SIZE = 4096

SAMPLE_RATE = 16000
VOICE_THRESHOLD = 10000
SILENCE_LIMIT = 8
MIN_SPEECH_CHUNKS = 5
SPACE_DELAY = 4.0

AUTOCORRECT_CUTOFF = 0.78

SUBJECT_FILE = "./vocabulary/subject.csv"
VERB_FILE = "./vocabulary/verbs.csv"
NEED_FILE = "./vocabulary/needs.csv"
WANT_FILE = "./vocabulary/wants.csv"
OBJECT_FILE = "./vocabulary/objects.csv"
LEARNED_FILE = "./vocabulary/learned.csv"

GRID = [
    ["e", "t", "a", "o", "i"],
    ["n", "s", "h", "r", "d"],
    ["l", "u", "c", "m", "f"],
    ["y", "w", "g", "p", "b"],
    ["v", "k", "x", "q", "j"]
]

EMERGENCY = {
    "help": "Please help me immediately!",
    "emergency": "This is an emergency! Please help!",
    "danger": "I am in danger!",
    "doctor": "I need a doctor immediately!",
    "pain": "I am in pain!",
    "stop": "Please stop immediately!"
}

SHORTCUTS = {
    "u": "you",
    "r": "are",
    "y": "why",
    "ur": "your",
    "im": "i am",
    "dont": "do not",
    "cant": "cannot",
    "wont": "will not",
    "pls": "please",
    "plz": "please",
    "msg": "message",
    "med": "medicine",
    "doc": "doctor",
    "thx": "thank you",
    "grt": "Hi, my name is Wishwas. I am fine. How are you?",
    "dcm": "Hi, I am a specially abled person. I cannot hear or speak but I can use this communication system to talk to you.",
    "ok": "okay",
    "ik": "I know",
    "n": "naah",
    "yh": "yeah",
    "papa": "I have two fathers Saksham and Dewansh"
}


def load_csv_words(filename):
    words = []

    try:
        with open(
            filename,
            "r",
            encoding="utf-8"
        ) as f:
            reader = csv.reader(f)

            for row in reader:
                for item in row:
                    item = item.strip().lower()

                    if item:
                        words.append(item)

    except Exception as e:
        print("[CSV ERROR]", filename, e)

    return words


SUBJECTS = load_csv_words(SUBJECT_FILE)
VERBS = load_csv_words(VERB_FILE)
NEEDS = load_csv_words(NEED_FILE)
WANTS = load_csv_words(WANT_FILE)
OBJECTS = load_csv_words(OBJECT_FILE)
LEARNED = load_csv_words(LEARNED_FILE)

SUBJECTS_SET = set(SUBJECTS)
VERBS_SET = set(VERBS)
NEEDS_SET = set(NEEDS)
WANTS_SET = set(WANTS)
OBJECTS_SET = set(OBJECTS)

VOCABULARY = sorted(
    set(
        SUBJECTS
        + VERBS
        + NEEDS
        + WANTS
        + OBJECTS
        + LEARNED
        + list(EMERGENCY.keys())
    )
)

VOCAB_WORDS = sorted(
    set(
        word
        for item in VOCABULARY
        for word in item.split()
        if len(word) > 2
    )
)

LEARNED_SENTENCES = {
    item.lower().strip(): item.strip()
    for item in LEARNED
    if item.strip()
}


def normalize_text(text):
    words = text.lower().strip().split()
    output = []

    for word in words:
        if word in SHORTCUTS:
            output.extend(
                SHORTCUTS[word].lower().split()
            )
        else:
            output.append(word)

    return " ".join(output)


def autocorrect_word(word):
    word = word.lower().strip()

    if not word:
        return word

    if len(word) <= 2:
        return word

    if word in VOCAB_WORDS:
        return word

    match = difflib.get_close_matches(
        word,
        VOCAB_WORDS,
        n=1,
        cutoff=AUTOCORRECT_CUTOFF
    )

    if not match:
        return word

    candidate = match[0]

    if abs(len(candidate) - len(word)) > 2:
        return word

    return candidate


def autocorrect_text(text):
    corrected = []

    for word in text.split():
        corrected.append(
            autocorrect_word(word)
        )

    return " ".join(corrected)


def preprocess(text):
    text = normalize_text(text)

    if not text:
        return ""

    corrected = autocorrect_text(text)

    return corrected


def learned_sentence(text):
    key = text.lower().strip()

    if key in LEARNED_SENTENCES:
        return LEARNED_SENTENCES[key]

    return None


def subject_info(subject):
    subject = subject.lower()

    if subject == "i":
        return "I", "need", "want", "am"

    if subject == "you":
        return "You", "need", "want", "are"

    if subject == "he":
        return "He", "needs", "wants", "is"

    if subject == "she":
        return "She", "needs", "wants", "is"

    if subject == "it":
        return "It", "needs", "wants", "is"

    if subject == "we":
        return "We", "need", "want", "are"

    if subject == "they":
        return "They", "need", "want", "are"

    return "I", "need", "want", "am"


def find_subject(words):
    if words and words[0] in SUBJECTS_SET:
        return words[0]

    return "i"


def find_need_item(words):
    for word in words:
        if word in NEEDS_SET:
            return word

    return None


def find_want_item(words):
    for word in words:
        if word in WANTS_SET:
            return word

    return None


def find_object(words):
    for word in words:
        if word in OBJECTS_SET:
            return word

    return None


def find_verb(words):
    for word in words:
        if word in VERBS_SET:
            return word

    return None


def add_article(word):
    if word in {
        "water",
        "food",
        "medicine",
        "help"
    }:
        return word

    if word in {
        "doctor",
        "book",
        "phone",
        "pen"
    }:
        return "a " + word

    if word in {
        "hospital",
        "school",
        "market",
        "home"
    }:
        return "the " + word

    return word


def make_ing(word):
    if word.endswith("ie"):
        return word[:-2] + "ying"

    if word.endswith("e") and word != "be":
        return word[:-1] + "ing"

    return word + "ing"


def build_sentence(text):
    text = preprocess(text).strip()
    if not text:
        return ""

    key = text.lower().strip()
    if key in EMERGENCY:
        return EMERGENCY[key]

    learned = learned_sentence(text)
    if learned:
        return learned[0].upper() + learned[1:]

    words = text.split()
    subject = find_subject(words)
    subject_text, need_verb, want_verb, aux = subject_info(subject)
    need_item = find_need_item(words)
    want_item = find_want_item(words)
    verb = find_verb(words)
    object_word = find_object(words)

    if len(words) == 1 and words[0] in SUBJECTS_SET:
        return subject_text + "."

    if need_item:
        return f"{subject_text} {need_verb} {add_article(need_item)}."

    if want_item:
        return f"{subject_text} {want_verb} {add_article(want_item)}."

    if verb:
        verb_form = make_ing(verb)
        if verb in {"go", "come"} and object_word:
            destination = "home" if object_word == "home" else "to " + add_article(object_word)
            return f"{subject_text} {aux} {verb_form} {destination}."
        if object_word:
            return f"{subject_text} {aux} {verb_form} {add_article(object_word)}."
        return f"{subject_text} {aux} {verb_form}."

    if len(words) >= 2 and words[0] in SUBJECTS_SET:
        raw = " ".join(words)
        return ollama_process(raw, fallback=raw)

    return ollama_process(" ".join(words), fallback=" ".join(words))


def ollama_process(text, fallback=None):
    prompt = (
        "Correct the grammar of this short communication sentence. "
        "Preserve its exact meaning and all important words. "
        "Use simple English, one sentence, maximum 15 words. "
        "Do not explain or add information.\nInput: " + text + "\nOutput:"
    )
    try:
        response = requests.post(
            OLLAMA_URL,
            json={
                "model": OLLAMA_MODEL,
                "prompt": prompt,
                "stream": False,
                "options": {"temperature": 0, "num_predict": 24}
            },
            timeout=OLLAMA_TIMEOUT
        )
        response.raise_for_status()
        output = response.json().get("response", "").strip().strip('"\' ')
        output = " ".join(output.split())
        if not output or len(output.split()) > 20:
            raise ValueError("Invalid Ollama response")
        if not output.endswith((".", "!", "?")):
            output += "."
        return output[0].upper() + output[1:]
    except Exception as exc:
        print("[OLLAMA FALLBACK]", exc)
        result = (fallback if fallback is not None else text).strip()
        if not result:
            return ""
        result = result[0].upper() + result[1:]
        return result if result.endswith((".", "!", "?")) else result + "."



print()
print("================================")
print("       WISHWAS PI SERVER")
print("================================")
print("Vocabulary")
print("Subjects :", len(SUBJECTS))
print("Verbs    :", len(VERBS))
print("Needs    :", len(NEEDS))
print("Wants    :", len(WANTS))
print("Objects  :", len(OBJECTS))
print("Learned  :", len(LEARNED))
print("Total vocabulary words :", len(VOCAB_WORDS))
print("================================")
print()


tts_queue = asyncio.Queue()


def synthesize_piper(text):
    """Generate one utterance as 22050 Hz, mono, signed 16-bit PCM WAV."""
    with tempfile.TemporaryDirectory(prefix="wishwas_tts_") as temp_dir:
        wav_path = os.path.join(temp_dir, "speech.wav")
        command = [
            PIPER, "--model", PIPER_MODEL, "--config", PIPER_CONFIG,
            "--length_scale", "1.22", "--output_file", wav_path
        ]
        result = subprocess.run(
            command, input=(text.strip() + "\n").encode("utf-8"),
            stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, timeout=45
        )
        if result.returncode != 0 or not os.path.exists(wav_path):
            raise RuntimeError(result.stderr.decode(errors="replace")[-1000:])
        with wave.open(wav_path, "rb") as wf:
            if wf.getframerate() != SPEAKER_SAMPLE_RATE or wf.getnchannels() != SPEAKER_CHANNELS or wf.getsampwidth() != 2:
                raise RuntimeError("Unexpected Piper WAV format; expected 22050 Hz mono 16-bit PCM")
            return wf.readframes(wf.getnframes())


async def safe_send(ws, message):
    try:
        await ws.send(message)
        return True
    except Exception:
        return False


async def stream_speaker_audio(ws, pcm):
    # ESP32 protocol: text start marker, binary PCM frames, text end marker.
    if not await safe_send(ws, f"SPK:START:{SPEAKER_SAMPLE_RATE}:{SPEAKER_CHANNELS}:16"):
        return False
    for offset in range(0, len(pcm), SPEAKER_CHUNK_SIZE):
        try:
            await ws.send(pcm[offset:offset + SPEAKER_CHUNK_SIZE])
        except Exception:
            return False
        await asyncio.sleep(0)
    return await safe_send(ws, "SPK:END")


async def tts_worker():
    while True:
        ws, state, speech_text = await tts_queue.get()
        try:
            if not state["connected"]:
                continue
            state["tts_active"] = True
            state["mic_paused"] = True
            state["recording"] = False
            state["audio_buffer"].clear()
            await safe_send(ws, "MIC:PAUSE")
            await safe_send(ws, "TTS:" + speech_text)
            print("\n[TTS]", speech_text)

            pcm = await asyncio.to_thread(synthesize_piper, speech_text)
            if not state["connected"]:
                continue
            if not await stream_speaker_audio(ws, pcm):
                raise ConnectionError("Speaker audio transmission failed")

            # Wait for the ESP32/MAX98357A playback buffer to drain.
            playback_seconds = len(pcm) / (SPEAKER_SAMPLE_RATE * 2 * SPEAKER_CHANNELS)
            await asyncio.sleep(playback_seconds + 0.25)
            if state["connected"]:
                await safe_send(ws, "TTS:DONE")
                await safe_send(ws, "MIC:RESUME")
                await safe_send(ws, "FINGER:-")
                await safe_send(ws, "WORD:CLEAR")
            state["selected_row"] = None
            state["recording"] = False
            state["audio_buffer"].clear()
            state["silence_counter"] = 0
            state["speech_chunks"] = 0
            state["mic_paused"] = False
            state["tts_active"] = False
            state["last_input_time"] = time.monotonic()
            print("[TTS] PLAYBACK COMPLETE - FLEX READY")
        except Exception as exc:
            print("[TTS ERROR]", exc)
            state["tts_active"] = False
            state["mic_paused"] = False
            state["selected_row"] = None
            if state["connected"]:
                await safe_send(ws, "SPK:END")
                await safe_send(ws, "TTS:DONE")
                await safe_send(ws, "MIC:RESUME")
        finally:
            tts_queue.task_done()


def current_word(sentence):

    sentence = sentence.rstrip()

    if not sentence:
        return ""

    return sentence.split()[-1]


async def process_flex(
    command,
    ws,
    state
):

    if not state["connected"]:
        return

    if state["tts_active"]:
        return

    command = command.strip()

    if command in (
        "1",
        "2",
        "3",
        "4",
        "5"
    ):

        value = int(command)

        if state["selected_row"] is None:

            state["selected_row"] = \
                value - 1

            state["last_input_time"] = \
                time.monotonic()

            await safe_send(
                ws,
                "FINGER:" + command
            )

            await safe_send(
                ws,
                "WORD:" +
                current_word(
                    state["sentence"]
                )
            )

        else:

            row = state["selected_row"]
            column = value - 1

            letter = GRID[row][column]

            state["sentence"] += letter

            state["selected_row"] = None

            state["last_input_time"] = \
                time.monotonic()

            await safe_send(
                ws,
                "WORD:" +
                current_word(
                    state["sentence"]
                )
            )

        return

    if command == "BACKSPACE":

        sentence = \
            state["sentence"].rstrip()

        if " " in sentence:

            sentence = \
                sentence.rsplit(
                    " ",
                    1
                )[0].rstrip()

        else:

            sentence = ""

        state["sentence"] = sentence
        state["selected_row"] = None
        state["last_input_time"] = \
            time.monotonic()

        await safe_send(
            ws,
            "WORD:" +
            current_word(
                state["sentence"]
            )
        )

        print(
            "[FLEX] BACKSPACE ->",
            repr(
                state["sentence"]
            )
        )

        return

    if command == "ENTER":

        text = \
            state["sentence"].strip()

        state["sentence"] = ""
        state["selected_row"] = None
        state["last_input_time"] = \
            time.monotonic()

        if not text:
            return

        print()
        print("[INPUT]", text)

        speech_text = \
            build_sentence(text)

        print(
            "[PROCESSED]",
            speech_text
        )

        state["tts_active"] = True
        state["mic_paused"] = True

        await safe_send(
            ws,
            "WORD:CLEAR"
        )

        await tts_queue.put(
            (
                ws,
                state,
                speech_text
            )
        )

        return


async def auto_space_loop(
    ws,
    state
):

    while True:

        await asyncio.sleep(
            0.25
        )

        if not state["connected"]:
            continue

        if state["tts_active"]:
            continue

        if state["selected_row"] is not None:
            continue

        if not state["sentence"]:
            continue

        if state["sentence"].endswith(" "):
            continue

        if (
            time.monotonic()
            - state["last_input_time"]
            >= SPACE_DELAY
        ):

            state["sentence"] += " "

            state["last_input_time"] = \
                time.monotonic()

            await safe_send(
                ws,
                "WORD:CLEAR"
            )

            print("[AUTO SPACE]")


def calculate_rms(pcm):

    if not pcm:
        return 0

    total = sum(
        x * x
        for x in pcm
    )

    return (
        total / len(pcm)
    ) ** 0.5


async def process_audio(
    audio,
    ws,
    state
):

    if not state["connected"]:
        return

    if state["mic_paused"]:
        return

    if state["tts_active"]:
        return

    if len(audio) % 2:
        return

    pcm = array.array(
        "h"
    )

    pcm.frombytes(
        audio
    )

    rms = calculate_rms(
        pcm
    )

    if rms > VOICE_THRESHOLD:

        state["recording"] = True
        state["silence_counter"] = 0
        state["speech_chunks"] += 1

        state["audio_buffer"].append(
            audio
        )

    elif state["recording"]:

        state["audio_buffer"].append(
            audio
        )

        state["silence_counter"] += 1

        if (
            state["silence_counter"]
            >= SILENCE_LIMIT
        ):

            state["recording"] = False

            if (
                state["speech_chunks"]
                >= MIN_SPEECH_CHUNKS
            ):

                audio_data = b"".join(
                    state["audio_buffer"]
                )

                state["audio_buffer"].clear()
                state["silence_counter"] = 0
                state["speech_chunks"] = 0

                asyncio.create_task(
                    whisper_task(
                        audio_data,
                        ws,
                        state
                    )
                )

            else:

                state["audio_buffer"].clear()
                state["silence_counter"] = 0
                state["speech_chunks"] = 0


async def whisper_task(
    audio_data,
    ws,
    state
):

    if not state["connected"]:
        return

    if state["tts_active"]:
        return

    temp_path = None

    try:

        with tempfile.NamedTemporaryFile(
            suffix=".wav",
            delete=False
        ) as raw_file:

            temp_path = raw_file.name

        with wave.open(
            temp_path,
            "wb"
        ) as wf:

            wf.setnchannels(1)
            wf.setsampwidth(2)
            wf.setframerate(
                SAMPLE_RATE
            )
            wf.writeframes(
                audio_data
            )

        result = await asyncio.to_thread(
            subprocess.run,
            [
                WHISPER,
                "-m",
                WHISPER_MODEL,
                "-f",
                temp_path,
                "-t",
                "4",
                "-nt"
            ],
            capture_output=True,
            text=True
        )

        if not state["connected"]:
            return

        text = result.stdout.strip()

        lines = []

        for line in text.splitlines():

            line = line.strip()

            if not line:
                continue

            if line.startswith("["):

                if "]" in line:

                    line = line.split(
                        "]",
                        1
                    )[1].strip()

            if line:
                lines.append(line)

        final_text = \
            " ".join(lines).strip()

        if final_text:

            print(
                "[STT]",
                final_text
            )

            await safe_send(
                ws,
                "STT:" + final_text
            )

    except Exception as e:

        print(
            "[STT ERROR]",
            e
        )

    finally:

        if temp_path:

            try:
                os.remove(
                    temp_path
                )
            except:
                pass


async def handle_client(ws):

    state = {
        "recording": False,
        "audio_buffer": [],
        "silence_counter": 0,
        "speech_chunks": 0,
        "selected_row": None,
        "sentence": "",
        "mic_paused": False,
        "tts_active": False,
        "connected": True,
        "last_input_time": time.monotonic()
    }

    print()
    print("================================")
    print("[ESP32] CONNECTED")
    print(
        "Client:",
        ws.remote_address
    )
    print("================================")

    auto_task = asyncio.create_task(
        auto_space_loop(
            ws,
            state
        )
    )

    try:

        await safe_send(
            ws,
            "STATUS:CONNECTED"
        )

        await safe_send(
            ws,
            "STATUS:READY"
        )

        async for message in ws:

            if isinstance(
                message,
                bytes
            ):

                await process_audio(
                    message,
                    ws,
                    state
                )

                continue

            command = message.strip()

            if command == "STATUS:READY":

                state["connected"] = True
                state["tts_active"] = False
                state["mic_paused"] = False

                print(
                    "[ESP32] READY"
                )

                await safe_send(
                    ws,
                    "STATUS:CONNECTED"
                )

                continue

            if command == "STATUS:CONNECTED":

                state["connected"] = True

                print(
                    "[ESP32] CONNECTION CONFIRMED"
                )

                continue

            if command == "STATUS:DISCONNECTED":

                state["connected"] = False

                print(
                    "[ESP32] DISCONNECTED"
                )

                continue

            if command.startswith(
                "FINGER:"
            ):
                continue

            if command == "MIC:PAUSE":

                state["mic_paused"] = True

                continue

            if command == "MIC:RESUME":

                state["mic_paused"] = False

                continue

            await process_flex(
                command,
                ws,
                state
            )

    except websockets.exceptions.ConnectionClosed:

        pass

    except Exception as e:

        print(
            "[ESP32 ERROR]",
            e
        )

    finally:

        state["connected"] = False
        state["tts_active"] = False
        state["mic_paused"] = True
        state["selected_row"] = None

        print()
        print("================================")
        print("[ESP32] DISCONNECTED")
        print("================================")
        print()

        auto_task.cancel()

        try:
            await auto_task
        except:
            pass


async def main():

    asyncio.create_task(
        tts_worker()
    )

    print(
        "Server      : READY"
    )

    print(
        "IP          : 10.42.0.1"
    )

    print(
        "Port        : 8765"
    )

    print(
        "ESP32       : WAITING"
    )

    print(
        "STT         : READY"
    )

    print(
        "TTS         : PIPER -> ESP32/MAX98357A"
    )

    print("LLM         : Ollama / " + OLLAMA_MODEL)

    print(
        "Autocorrect : CSV VOCABULARY"
    )

    print()

    async with websockets.serve(
        handle_client,
        HOST,
        PORT,
        max_size=None,
        ping_interval=20,
        ping_timeout=20
    ):

        await asyncio.Future()


if __name__ == "__main__":

    try:

        asyncio.run(
            main()
        )

    except KeyboardInterrupt:

        print()
        print(
            "WISHWAS SERVER STOPPED"
        )