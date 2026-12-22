#include <WiFi.h>
#include <WebSocketsClient.h>
#include <ESP_I2S.h>
#include <Adafruit_GFX.h>
#include <Adafruit_ST7735.h>

#define F1 33
#define F2 35
#define F3 34
#define F4 39
#define F5 36

const int flexPins[5] = {F1, F2, F3, F4, F5};

#define MIC_BCLK 16
#define MIC_WS   17
#define MIC_SD   4

#define SPK_BCLK 26
#define SPK_LRC  25
#define SPK_DIN  13

#define TFT_CS   18
#define TFT_DC   19
#define TFT_RST  23
#define TFT_SCLK 21
#define TFT_MOSI 22

const char* WIFI_SSID = "WISHWAS";
const char* WIFI_PASS = "YOUR_WIFI_PASSWORD";

const char* WS_HOST = "10.42.0.1";
const uint16_t WS_PORT = 8765;
const char* WS_PATH = "/";

I2SClass micI2S(I2S_NUM_0);
I2SClass speakerI2S(I2S_NUM_1);
bool speakerReady = false;
bool speakerStreamActive = false;

const uint32_t MIC_SAMPLE_RATE = 16000;
const uint32_t SPK_SAMPLE_RATE = 22050;
const size_t SPK_MAX_MONO_SAMPLES = 2048;
int16_t speakerMono[SPK_MAX_MONO_SAMPLES];
int16_t speakerStereo[SPK_MAX_MONO_SAMPLES * 2];
WebSocketsClient webSocket;

Adafruit_ST7735 tft(
  TFT_CS,
  TFT_DC,
  TFT_MOSI,
  TFT_SCLK,
  TFT_RST
);

/* ================= FLEX ================= */

int straightValue[5];
int bentValue[5];
int triggerDelta[5];
int releaseDelta[5];

int activeFinger = -1;

bool fingerPressed = false;
bool systemReady = false;
bool ttsActive = false;
bool micPaused = false;

unsigned long fingerStart = 0;

const unsigned long LONG_PRESS_TIME = 1500;
const unsigned long FINGER_TIMEOUT = 3000;

/* ================= CALIBRATION ================= */

const unsigned long CALIBRATION_TIME = 2000;
const unsigned long CALIBRATION_GAP = 50;

/* ================= TFT ================= */

String currentFinger = "-";
String currentWord = "";
String currentSTT = "";
String currentTTS = "";

/* ================= AUDIO ================= */

const int AUDIO_SAMPLES = 1600;

int32_t audioSamples[AUDIO_SAMPLES];
int16_t audioPCM[AUDIO_SAMPLES];

/* ================================================= */
/*                     TFT                          */
/* ================================================= */

void centerText(
  String text,
  int y,
  uint16_t color
) {
  tft.setTextSize(1);
  tft.setTextColor(color);

  int width = text.length() * 6;
  int x = (160 - width) / 2;

  if (x < 0)
    x = 0;

  tft.setCursor(x, y);
  tft.print(text);
}

void calibrationScreen(
  String title,
  String instruction
) {
  tft.fillScreen(ST77XX_BLACK);

  centerText(
    "WISHWAS",
    15,
    ST77XX_WHITE
  );

  centerText(
    title,
    40,
    ST77XX_YELLOW
  );

  centerText(
    instruction,
    65,
    ST77XX_WHITE
  );
}

/* ================================================= */
/*                CALIBRATION                       */
/* ================================================= */

int sampleCalibrationValue(
  int pin
) {
  unsigned long startTime = millis();

  long total = 0;
  long count = 0;

  while (
    millis() - startTime <
    CALIBRATION_TIME
  ) {

    total += analogRead(pin);
    count++;

    delay(5);
  }

  if (count == 0)
    return 0;

  return total / count;
}

void calibrateFlex() {

  tft.fillScreen(
    ST77XX_BLACK
  );

  centerText(
    "WISHWAS",
    25,
    ST77XX_WHITE
  );

  centerText(
    "CALIBRATION",
    50,
    ST77XX_YELLOW
  );

  delay(1000);

  for (
    int f = 0;
    f < 5;
    f++
  ) {

    /* -------- STRAIGHT -------- */

    calibrationScreen(
      "FINGER " +
      String(f + 1),
      "KEEP STRAIGHT"
    );

    delay(300);

    straightValue[f] =
      sampleCalibrationValue(
        flexPins[f]
      );

    delay(
      CALIBRATION_GAP
    );

    /* -------- BENT -------- */

    calibrationScreen(
      "FINGER " +
      String(f + 1),
      "BEND FINGER"
    );

    delay(300);

    bentValue[f] =
      sampleCalibrationValue(
        flexPins[f]
      );

    delay(
      CALIBRATION_GAP
    );

    /* -------- THRESHOLDS -------- */

    int difference =
      abs(
        straightValue[f] -
        bentValue[f]
      );

    triggerDelta[f] =
      max(
        70,
        (int)(
          difference * 0.35
        )
      );

    releaseDelta[f] =
      max(
        25,
        (int)(
          triggerDelta[f] * 0.50
        )
      );

    Serial.print(
      "F"
    );

    Serial.print(
      f + 1
    );

    Serial.print(
      " | Straight="
    );

    Serial.print(
      straightValue[f]
    );

    Serial.print(
      " | Bent="
    );

    Serial.print(
      bentValue[f]
    );

    Serial.print(
      " | Difference="
    );

    Serial.print(
      difference
    );

    Serial.print(
      " | Trigger="
    );

    Serial.print(
      triggerDelta[f]
    );

    Serial.print(
      " | Release="
    );

    Serial.println(
      releaseDelta[f]
    );

    delay(
      CALIBRATION_GAP
    );
  }

  tft.fillScreen(
    ST77XX_BLACK
  );

  centerText(
    "CALIBRATION",
    35,
    ST77XX_YELLOW
  );

  centerText(
    "COMPLETE",
    55,
    ST77XX_GREEN
  );

  delay(1000);
}

/* ================================================= */
/*                    TEXT WRAP                    */
/* ================================================= */

String wrapText(
  String text,
  int maxChars
) {
  String result = "";
  String line = "";

  int start = 0;

  while (
    start < text.length()
  ) {

    while (
      start < text.length() &&
      text[start] == ' '
    ) {
      start++;
    }

    if (
      start >= text.length()
    )
      break;

    int space =
      text.indexOf(
        ' ',
        start
      );

    String word;

    if (space == -1) {

      word =
        text.substring(start);

      start =
        text.length();

    } else {

      word =
        text.substring(
          start,
          space
        );

      start =
        space + 1;
    }

    if (
      word.length() == 0
    )
      continue;

    if (
      line.length() == 0
    ) {

      line = word;

    } else if (
      line.length() +
      1 +
      word.length()
      <= maxChars
    ) {

      line += " ";
      line += word;

    } else {

      result += line;
      result += "\n";

      line = word;
    }
  }

  if (
    line.length() > 0
  )
    result += line;

  return result;
}

/* ================================================= */
/*                     HEADER                       */
/* ================================================= */

void drawHeader() {

  tft.fillRect(
    0,
    0,
    160,
    19,
    ST77XX_BLACK
  );

  tft.setTextSize(1);

  tft.setTextColor(
    ST77XX_WHITE
  );

  tft.setCursor(
    4,
    6
  );

  tft.print(
    "WISHWAS"
  );

  tft.setTextColor(
    ST77XX_GREEN
  );

  tft.setCursor(
    108,
    6
  );

  tft.print(
    "ONLINE"
  );

  tft.drawLine(
    4,
    18,
    156,
    18,
    ST77XX_WHITE
  );
}

/* ================================================= */
/*                  ACTION AREA                     */
/* ================================================= */

void drawActionArea() {

  tft.fillRect(
    0,
    19,
    160,
    32,
    ST77XX_BLACK
  );

  if (ttsActive) {

    tft.setTextSize(1);

    tft.setTextColor(
      ST77XX_GREEN
    );

    tft.setCursor(
      4,
      23
    );

    tft.print(
      "TTS"
    );

    String wrapped =
      wrapText(
        currentTTS,
        24
      );

    int y = 34;
    int start = 0;

    while (
      start < wrapped.length() &&
      y <= 48
    ) {

      int nl =
        wrapped.indexOf(
          '\n',
          start
        );

      String line;

      if (nl == -1) {

        line =
          wrapped.substring(
            start
          );

        start =
          wrapped.length();

      } else {

        line =
          wrapped.substring(
            start,
            nl
          );

        start =
          nl + 1;
      }

      tft.setCursor(
        4,
        y
      );

      tft.print(
        line
      );

      y += 8;
    }

    return;
  }

  tft.setTextSize(1);

  tft.setTextColor(
    ST77XX_YELLOW
  );

  tft.setCursor(
    4,
    23
  );

  tft.print(
    "FINGER"
  );

  tft.setTextColor(
    ST77XX_WHITE
  );

  tft.setCursor(
    58,
    23
  );

  tft.print(
    currentFinger
  );

  tft.setTextColor(
    ST77XX_YELLOW
  );

  tft.setCursor(
    4,
    39
  );

  tft.print(
    "WORD"
  );

  tft.setTextColor(
    ST77XX_WHITE
  );

  tft.setCursor(
    58,
    39
  );

  tft.print(
    currentWord
  );
}

/* ================================================= */
/*                    STT AREA                      */
/* ================================================= */

void drawSTTArea() {

  tft.fillRect(
    0,
    51,
    160,
    77,
    ST77XX_BLACK
  );

  tft.setTextSize(1);

  tft.setTextColor(
    ST77XX_CYAN
  );

  tft.setCursor(
    4,
    55
  );

  tft.print(
    "STT"
  );

  String wrapped =
    wrapText(
      currentSTT,
      25
    );

  int y = 67;
  int start = 0;

  while (
    start < wrapped.length() &&
    y <= 121
  ) {

    int nl =
      wrapped.indexOf(
        '\n',
        start
      );

    String line;

    if (nl == -1) {

      line =
        wrapped.substring(
          start
        );

      start =
        wrapped.length();

    } else {

      line =
        wrapped.substring(
          start,
          nl
        );

      start =
        nl + 1;
    }

    tft.setCursor(
      4,
      y
    );

    tft.print(
      line
    );

    y += 9;
  }
}

/* ================================================= */
/*                  FLEX READING                   */
/* ================================================= */

int readFlex(
  int pin
) {
  long total = 0;

  for (
    int i = 0;
    i < 5;
    i++
  ) {

    total +=
      analogRead(pin);

    delay(2);
  }

  return total / 5;
}

/* ================================================= */
/*                  FLEX PROCESS                   */
/* ================================================= */

void processFlex() {

  if (!systemReady)
    return;

  if (ttsActive)
    return;

  if (micPaused)
    return;

  int values[5];
  int deltas[5];

  for (
    int i = 0;
    i < 5;
    i++
  ) {

    values[i] =
      readFlex(
        flexPins[i]
      );

    deltas[i] =
      abs(
        values[i] -
        straightValue[i]
      );
  }

  /* ================= START ================= */

  if (!fingerPressed) {

    int strongestFinger = -1;
    int strongestDelta = 0;

    for (
      int i = 0;
      i < 5;
      i++
    ) {

      if (
        deltas[i] >
        triggerDelta[i]
      ) {

        if (
          deltas[i] >
          strongestDelta
        ) {

          strongestDelta =
            deltas[i];

          strongestFinger =
            i;
        }
      }
    }

    if (
      strongestFinger != -1
    ) {

      activeFinger =
        strongestFinger;

      fingerStart =
        millis();

      fingerPressed =
        true;

      currentFinger =
        String(
          activeFinger + 1
        );

      sendCommand(
        "FINGER:" +
        currentFinger
      );

      drawActionArea();

      Serial.print(
        "[FLEX] FINGER "
      );

      Serial.print(
        activeFinger + 1
      );

      Serial.println(
        " START"
      );
    }

    return;
  }

  /* ================= RELEASE ================= */

  unsigned long duration =
    millis() -
    fingerStart;

  int releaseThreshold =
    max(
      25,
      (int)(
        triggerDelta[
          activeFinger
        ] * 0.50
      )
    );

  bool released =
    deltas[
      activeFinger
    ] <= releaseThreshold;

  bool timeout =
    duration >=
    FINGER_TIMEOUT;

  if (
    released ||
    timeout
  ) {

    String command;

    if (
      activeFinger == 0
    ) {

      command = "1";

    } else if (
      activeFinger == 1
    ) {

      if (
        duration >=
        LONG_PRESS_TIME
      )
        command = "ENTER";
      else
        command = "2";

    } else if (
      activeFinger == 2
    ) {

      if (
        duration >=
        LONG_PRESS_TIME
      )
        command = "BACKSPACE";
      else
        command = "3";

    } else if (
      activeFinger == 3
    ) {

      command = "4";

    } else {

      command = "5";
    }

    sendCommand(
      command
    );

    Serial.print(
      "[FLEX] FINGER "
    );

    Serial.print(
      activeFinger + 1
    );

    Serial.print(
      " END | "
    );

    Serial.print(
      duration
    );

    Serial.print(
      " ms | "
    );

    Serial.println(
      command
    );

    fingerPressed =
      false;

    activeFinger =
      -1;

    delay(50);
  }
}

/* ================================================= */
/*                  AUDIO SEND                     */
/* ================================================= */

void sendAudioChunk() {

  if (!systemReady)
    return;

  if (
    !webSocket.isConnected()
  )
    return;

  if (
    micPaused ||
    ttsActive
  )
    return;

  size_t bytesRead =
    micI2S.readBytes(
      (char*)audioSamples,
      sizeof(audioSamples)
    );

  if (
    bytesRead !=
    sizeof(audioSamples)
  )
    return;

  for (
    int i = 0;
    i < AUDIO_SAMPLES;
    i++
  ) {

    int32_t value =
      audioSamples[i] >>
      14;

    if (
      value >
      32767
    )
      value = 32767;

    if (
      value <
      -32768
    )
      value = -32768;

    audioPCM[i] =
      (int16_t)value;
  }

  webSocket.sendBIN(
    (uint8_t*)audioPCM,
    sizeof(audioPCM)
  );
}

/* ================================================= */
/*                  SPEAKER OUTPUT                  */
/* ================================================= */

void playSpeakerFrame(uint8_t* payload, size_t length) {
  if (!speakerReady || !speakerStreamActive || length < 4) return;

  size_t written = 0;

  while (written < length) {
    size_t n = speakerI2S.write(payload + written, length - written);
    if (n == 0) {
      delay(1);
      continue;
    }
    written += n;
  }
}

/* ================================================= */
/*                 WEBSOCKET EVENT                 */
/* ================================================= */

void sendCommand(
  String command
) {

  if (
    webSocket.isConnected()
  ) {

    webSocket.sendTXT(
      command
    );
  }
}

void webSocketEvent(
  WStype_t type,
  uint8_t* payload,
  size_t length
) {

  if (
    type ==
    WStype_CONNECTED
  ) {

    systemReady =
      true;

    ttsActive =
      false;

    micPaused =
      false;

    fingerPressed =
      false;

    activeFinger =
      -1;

    currentFinger =
      "-";

    currentWord =
      "";

    currentSTT =
      "";

    currentTTS =
      "";

    Serial.println(
      "[WS] CONNECTED TO PI"
    );

    drawHeader();
    drawActionArea();
    drawSTTArea();

    sendCommand(
      "STATUS:READY"
    );

    return;
  }

  if (
    type ==
    WStype_DISCONNECTED
  ) {

    systemReady =
      false;

    speakerStreamActive = false;
    ttsActive =
      false;

    micPaused =
      false;

    fingerPressed =
      false;

    activeFinger =
      -1;

    Serial.println(
      "[WS] DISCONNECTED"
    );

    tft.fillScreen(
      ST77XX_BLACK
    );

    centerText(
      "WISHWAS",
      30,
      ST77XX_WHITE
    );

    centerText(
      "OFFLINE",
      50,
      ST77XX_RED
    );

    centerText(
      "PI DISCONNECTED",
      70,
      ST77XX_RED
    );

    return;
  }

  if (type == WStype_BIN) {
    if (speakerStreamActive && ttsActive) playSpeakerFrame(payload, length);
    return;
  }

  if (
    type ==
    WStype_TEXT
  ) {

    String msg =
      String(
        (char*)payload
      );

    if (
      msg ==
      "STATUS:CONNECTED"
    ) {

      systemReady =
        true;

      drawHeader();

      return;
    }

    if (
      msg ==
      "STATUS:READY"
    ) {

      systemReady =
        true;

      drawHeader();

      return;
    }

    if (
      msg ==
      "MIC:PAUSE"
    ) {

      micPaused =
        true;

      return;
    }

    if (
      msg ==
      "MIC:RESUME"
    ) {

      micPaused =
        false;

      return;
    }

    if (msg.startsWith("SPK:START:")) {
      speakerStreamActive = speakerReady;
      micPaused = true;
      ttsActive = true;
      return;
    }

    if (msg == "SPK:END") {
      speakerStreamActive = false;
      return;
    }

    if (
      msg ==
      "TTS:DONE"
    ) {

      speakerStreamActive = false;
      ttsActive =
        false;

      micPaused =
        false;

      fingerPressed =
        false;

      activeFinger =
        -1;

      currentTTS =
        "";

      currentFinger =
        "-";

      currentWord =
        "";

      drawActionArea();
      drawSTTArea();

      Serial.println(
        "[TTS] DONE - FLEX READY"
      );

      return;
    }

    if (
      msg.startsWith(
        "FINGER:"
      )
    ) {

      currentFinger =
        msg.substring(7);

      if (!ttsActive)
        drawActionArea();

      return;
    }

    if (
      msg.startsWith(
        "WORD:"
      )
    ) {

      String word =
        msg.substring(5);

      if (
        word ==
        "CLEAR"
      ) {

        currentWord =
          "";

      } else {

        currentWord =
          word;
      }

      if (!ttsActive)
        drawActionArea();

      return;
    }

    if (
      msg.startsWith(
        "STT:"
      )
    ) {

      currentSTT =
        msg.substring(4);

      drawSTTArea();

      return;
    }

    if (
      msg.startsWith(
        "TTS:"
      )
    ) {

      currentTTS =
        msg.substring(4);

      if (
        currentTTS ==
        "DONE"
      )
        return;

      ttsActive =
        true;

      micPaused =
        true;

      speakerStreamActive =
        speakerReady;

      drawActionArea();

      return;
    }
  }
}

/* ================================================= */
/*                  WIFI CONNECT                    */
/* ================================================= */

void connectWiFi() {

  WiFi.mode(
    WIFI_STA
  );

  WiFi.begin(
    WIFI_SSID,
    WIFI_PASS
  );

  tft.fillScreen(
    ST77XX_BLACK
  );

  centerText(
    "WISHWAS",
    25,
    ST77XX_WHITE
  );

  centerText(
    "WIFI CONNECTING",
    50,
    ST77XX_YELLOW
  );

  while (
    WiFi.status() !=
    WL_CONNECTED
  ) {

    delay(300);
  }

  tft.fillScreen(
    ST77XX_BLACK
  );

  centerText(
    "WIFI CONNECTED",
    45,
    ST77XX_GREEN
  );

  delay(700);
}

/* ================================================= */
/*                    READY                         */
/* ================================================= */

void showReady() {

  tft.fillScreen(
    ST77XX_BLACK
  );

  centerText(
    "WISHWAS",
    30,
    ST77XX_WHITE
  );

  centerText(
    "SYSTEM READY",
    50,
    ST77XX_GREEN
  );

  centerText(
    "CONNECTING...",
    70,
    ST77XX_YELLOW
  );

  delay(700);

  tft.fillScreen(
    ST77XX_BLACK
  );

  drawHeader();
  drawActionArea();
  drawSTTArea();
}

/* ================================================= */
/*                     SETUP                        */
/* ================================================= */

void setup() {

  Serial.begin(
    115200
  );

  Serial.println("WISHWAS ESP32 - MIC 16/17/4, SPEAKER 26/25/13");

  analogReadResolution(
    12
  );

  tft.initR(
    INITR_BLACKTAB
  );

  tft.setRotation(
    1
  );

  tft.fillScreen(
    ST77XX_BLACK
  );

  calibrateFlex();

  micI2S.setPins(
    MIC_BCLK,
    MIC_WS,
    -1,
    MIC_SD
  );

  bool micReady = micI2S.begin(
    I2S_MODE_STD,
    MIC_SAMPLE_RATE,
    I2S_DATA_BIT_WIDTH_32BIT,
    I2S_SLOT_MODE_MONO,
    I2S_STD_SLOT_LEFT
  );

  speakerI2S.setPins(
    SPK_BCLK,
    SPK_LRC,
    SPK_DIN,
    -1
  );

  speakerReady = speakerI2S.begin(
    I2S_MODE_STD,
    SPK_SAMPLE_RATE,
    I2S_DATA_BIT_WIDTH_16BIT,
    I2S_SLOT_MODE_STEREO,
    I2S_STD_SLOT_BOTH
  );

  Serial.printf("[I2S] Microphone: %s\n", micReady ? "READY" : "FAILED");
  Serial.printf("[I2S] Speaker: %s\n", speakerReady ? "READY" : "FAILED");

  if (!micReady) {
    centerText("MIC I2S ERROR", 90, ST77XX_RED);
    while (true) delay(1000);
  }

  if (!speakerReady) {
    centerText("SPEAKER I2S ERROR", 90, ST77XX_RED);
    while (true) delay(1000);
  }

  connectWiFi();

  showReady();

  webSocket.begin(
    WS_HOST,
    WS_PORT,
    WS_PATH
  );

  webSocket.onEvent(
    webSocketEvent
  );

  webSocket.setReconnectInterval(
    2000
  );

  delay(500);

  systemReady =
    true;
}

/* ================================================= */
/*                      LOOP                        */
/* ================================================= */

void loop() {

  webSocket.loop();

  processFlex();

  sendAudioChunk();
}