# Phase 18 · Local readback comparison · 2026-12-27 UTC

**Keep eSpeak NG as default pending listening review.** On this Mac the selected compact voices reduced automated word edits from 71 to 34 over 127 words. Warm synthesis and browser readiness were slower. Recognition errors can reflect the recognizer, number formatting and punctuation. Human naturalness, pronunciation, actual device volume and room echo remain unverified.

## Try it locally

Run one command at a time from the root. The experimental path requires the installed Swift compiler and macOS 14 or later for voice traits. The helper is compiled into a temporary directory at launch. No package installs, voice downloads, persistent app audio or direct speaker calls. Only the browser plays returned audio after deliberate Start with readback enabled.

```sh
.venv/bin/python -m v2v.native
.venv/bin/python -m v2v.product --port 8818 --mac-voice en=en-GB,es=es-ES,fr=fr-FR,de=de-DE,hi=hi-IN,ar=ar-001,vi=vi-VN
# Stop with Ctrl-C. Return to the baseline with the following command.
.venv/bin/python -m v2v.product --port 8818
```

Choose a listed target such as Spanish to hear the candidate. The initial Urdu target still uses eSpeak NG. The existing checkbox shows the active backend and selected native locale. The option binds a generic target to a named locale or matches a fully qualified tag exactly. No region or script stripping for specific targets. Unconfigured languages keep their original exact eSpeak profile or remain text only. Invalid, missing or ambiguous bindings fail at launch with baseline instructions. A failed native request returns the translation and a text-only warning. Check meaning explains the missing audio. No automatic voice substitution.

## Implementation and coverage

[Apple voice discovery](https://developer.apple.com/documentation/avfaudio/avspeechsynthesisvoice/speechvoices()) and the installed SDK expose language, identifier and traits. Limit discovery to Apple compact identifiers with no traits. Exclude personal, novelty, third-party and super-compact profiles. Recheck identity before synthesis. Ten eligible voices appeared locally. A smoke probe returned mono 22,050 Hz Float32 for all ten. The seven launch locales above were measured with target-language material. The additional kn-IN, te-IN and bn-IN smoke probes used English test input only. No listener ratings for any voice. Existing [eSpeak inventory](../phase-5/README.md) is separate. No expansion of ASR or translation directions.

One reusable [AVSpeechSynthesizer.write](https://developer.apple.com/documentation/avfaudio/avspeechsynthesizer/write(_:tobuffercallback:)) worker receives unchanged text over pipes at 96% of the native default speaking rate. Keep punctuation and pauses. Copy callback frames in order and wait for delegate completion. Discard partial results on failure, detected client disconnect or an eight-second response timeout. Restart on the next request. Stop also cancels playback and queued results in the browser. Browser cancellation may not interrupt in-flight inference or immediately close a socket.

Cap output at 45 seconds. Convert once to mono PCM16 at 22,050 Hz. A windowed sinc filter handles supported noncanonical rates, tested with synthetic tones. Reject invalid data and RMS below 0.001. Limit gain to 2× with a 0.065 RMS target and 0.94 peak ceiling. No dynamic changes within phrases. Check meaning receives the same base64 samples and retains its 25-second ceiling and existing resampler.

At base `dfc6890` the reviewer's simulated 161-token case yielded a 160-token voice prefix despite forward rejection. Both checks now use the same 322-length request and reject token 161, invalid IDs and malformed UTF-8. The historical adapter remains unchanged. Controlled tests retain complete lengths 159 and 160. Suppressing EOS with real Small forced 161 IDs in both guarded paths. Voice checking fell back to labeled text. A separate real mismatch followed audio over conflicting written text. No extra recognition pass during normal speech.

## Measurements

Seven earlier synthetic scripts plus seven fresh scripts covered short replies, questions, names, prices, corrections and negation across seven languages. Same scripts in each arm. Earlier private samples had no human preference data. No official test material. The private player preserves actual output levels and requires manual Play. Compare names, quantities, pauses and polarity before judging preference.

| Measure | eSpeak NG | macOS compact |
|---|---:|---:|
| Cold engine through first English result, ms | 53 | 1,332 |
| First panel pass median / p95, ms | 2.54 / 3.17 | 71.86 / 652.16 |
| Warm repeat median / p95, ms | 2.55 / 3.10 | 67.77 / 114.68 |
| Parent / helper RSS sample, MiB | 64.9 / 0 | 67.3 / 50.0 |
| First panel audio duration, seconds | 49.55 | 55.19 |
| Synthesis failures / rail samples | 0 / 0 | 0 / 0 |
| Prior word edits / 87 | 45 | 24 |
| Fresh word edits / 40 | 26 | 10 |
| Empty voice checks / 14 | 1 | 0 |
| Browser ready median / p95, ms | 904 / 927 | 991 / 1,690 |

Cold includes helper compilation with the existing toolchain cache. First pass includes first use of six more locales. Warm repeats all 14 after initial use. RSS is sampled before loading recognition models, sequentially in one Python process, excluding OS services. Small greedy used the generated audio only. Scores include punctuation and count blanks. Gains varied. The earlier Spanish example gained one edit and the fresh German example gained two. The fresh Vietnamese baseline check was empty.

Muted Chrome alternated order for nine identical generated input pairs with shared Small and direct translation. Directions were en→es twice, es→fr, fr→es, de→fr, es→de, ur→en, en→fr and fr→de. All nine written outputs matched across backends. Both produced buffers in every case. Time runs from the loopback phrase request to construction of the browser AudioBuffer, including recognition, translation, synthesis, transport and decoding. Excludes capture, queued playback and physical devices. Linear percentiles on small samples, including first use. No latency guarantee.

## Future neural evaluation

Kokoro was absent and untested. The [model card](https://huggingface.co/hexgrad/Kokoro-82M) identifies Apache-2.0 weights. The [voice table](https://huggingface.co/hexgrad/Kokoro-82M/blob/main/VOICES.md) lists US and British English, Japanese, Mandarin, Spanish, French, Hindi, Italian and Brazilian Portuguese. No Urdu, Arabic or Vietnamese coverage in that table. Confirm exact dialects before any mapping. The table notes thin non-English support and short-utterance risks.

For a future US English pilot, [model metadata](https://huggingface.co/api/models/hexgrad/Kokoro-82M/tree/main) and [voice metadata](https://huggingface.co/api/models/hexgrad/Kokoro-82M/tree/main/voices) at revision `f3ff3571791e39611d31c381e3a41a3af07b4987` give 327,212,226 bytes for kokoro-v1_0.pth, 2,351 for config.json and 523,425 for af_heart.pt. **327,738,002 bytes of model assets**. The [Kokoro 0.9.4 wheel](https://pypi.org/pypi/kokoro/0.9.4/json) adds 32,592 bytes. Its direct dependencies include existing torch and NumPy plus missing huggingface-hub, loguru, misaki[en] ≥0.9.4 and transformers. Resolve transitive packages, phonemizer and language resources separately before approval. Their sizes are outside this asset total. Prevent automatic fetching. Voice files share the repository license label, but separate performer and redistribution permissions are unverified. Some Japanese voices have attribution entries. Review all voice, engine and Apple distribution terms before packaging. No download of packages or weights, installation or system change.

## Reproduce serially

The reviewer probe and comparison require ignored local fixtures on the review Mac. The study reads the existing seven-script verification file and a separate generated-script mapping in private/natural/fresh.json. It creates a new dated private directory each run. No inputs or audio belong in Git.

```sh
.venv/bin/python - < private/review-d234609/cap.py
.venv/bin/python -m pip check
.venv/bin/python -m pytest -q
.venv/bin/python -m pytest -q integrations/asr_real.py integrations/mt_real.py integrations/tts_real.py integrations/cascade_real.py integrations/meaning_real.py
.venv/bin/python -m pytest -q integrations/native_real.py
.venv/bin/python -m integrations.mic_browser
.venv/bin/python -m integrations.mic_browser --native
.venv/bin/python -m integrations.voice_study
.venv/bin/python -m integrations.voice_ready
.venv/bin/python -m v2v.verify_conversation --only report
```
