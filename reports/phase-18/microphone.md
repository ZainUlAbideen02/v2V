# Personal microphone translation · 2026-12-23 UTC

The previous Run local demo action selected the same development recording per source and denied microphone access. The normal product now serves a standalone loopback page. The --replay option preserves the isolated research application. No changes to room delivery.

The browser requests microphone access only on Start. It keeps a short pre-roll, detects a pause of about 600 ms, and sends each phrase as 16 kHz mono PCM to the local model process. Long turns split at 12 seconds. Input during processing and readback is ignored to avoid feedback. Stop discards the current phrase, aborts pending browser requests and releases tracks. The server may finish an in-flight inference. No audio or text is saved by the app. Machine translations and generic voice pronunciation can be wrong.

## Local checks

Run from the project root using the existing environment.

    .venv/bin/python -m pytest -q
    .venv/bin/python -m pytest -q integrations/asr_real.py integrations/mt_real.py integrations/tts_real.py integrations/cascade_real.py
    .venv/bin/python -m integrations.mic_browser
    .venv/bin/python -m v2v.verify_conversation --only report

250 ordinary and seven real model tests passed. Chrome used a temporary generated English fixture on its fake microphone with muted physical output. Two different phrases resulted in two distinct Urdu-script translations and non-silent playback buffers. The browser test verified no initial capture, release on Stop, language swap and denial recovery. No physical microphone, listening review or human accuracy assessment. Historical report verification passed all 17 journals against the original committed sources.

## 2026-12-23 UTC · Consecutive microphone phrases

The earlier processing restriction has changed. Audio capture continues while translating. Readback waits for an active phrase to finish. Two additional phrases can wait in memory. Stop discards pending work. The muted Chrome test now inserts a 1.5 s request delay with one second of silence between generated phrases. Both English phrases produced distinct Urdu text and non-silent buffers, in order. Verified with python -m integrations.mic_browser and pytest -q tests/test_microphone.py using the project environment. This checks input continuity, not transcript quality on human speech.
