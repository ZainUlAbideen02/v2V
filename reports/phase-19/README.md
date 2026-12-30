# Phase 19 · Checking meaning before playback

2026-12-30 UTC · Local research preview, based on `c70a4f2b1ee3d097aa9460f2c3255a2cee1b500e`. See the [earlier quality sprint](../phase-18/quality-sprint.md). This study measures abstentions separately from correct speech. It does not establish an overall accuracy improvement.

## What changed

- Turbo returns an empty transcript below a decoder score of −0.8 or for invalid scores. This triggers a repeat request before translation. This is an experimental threshold selected using generated data. The score is not a calibrated probability. Small remains the default.
- The microphone path compares supported negation markers, relative days and numeric cues. A detected discrepancy keeps the translated text and a warning on screen and omits audio. Check meaning then uses text. Same-language transcription bypasses these comparisons.
- On short negated instructions with one recognized quantity, the system can check a direct reverse route and try up to three direct candidates. A replacement must preserve checked cues and reproduce the normalized source words in the reverse direction. If none qualifies, the original text is marked for review. A successful round trip can still be wrong. This check adds inference time on these requests.
- Loop recovery now rejects name-only fragments, names moved between clauses and languages without supported negation checks. Other translation paths remain available. Names with different spelling, unsupported languages, ambiguous dates, idioms and numbers written as words are only partly covered. An unflagged answer can contain serious errors.

## Reproduce

Use the prepared local environment and ignored development panels. No microphone, audible playback, online inference or official test data. Run checks separately for timing studies.

```sh
.venv/bin/python -m pytest -q
.venv/bin/python -m pytest -q integrations/asr_real.py integrations/mt_real.py integrations/tts_real.py integrations/cascade_real.py integrations/meaning_real.py integrations/native_real.py integrations/neural_real.py integrations/fidelity_real.py
.venv/bin/python -m integrations.fidelity_study
.venv/bin/python -m integrations.turbo_browser
.venv/bin/python -m integrations.neural_browser
.venv/bin/python -m v2v.verify_conversation --only historical
.venv/bin/python -m v2v.verify_conversation --only report
```

Start the preview on a free port with the verified local assets.

```sh
.venv/bin/python -m v2v.product --port 8840 --turbo-for ur,en,vi,es,de --neural-voice ur=matcha,en=en-US/Eleanor,es=es-ES/Lucia,fr=fr-FR/Camille,de=de-DE/Lena,hi=hi-IN/Priya --mac-voice ar=ar-001,vi=vi-VN
```

Omit `--turbo-for` for Small. Omit both voice flags for eSpeak. The earlier baseline is available at the revision above. The Urdu voice remains research-only pending speaker clearance.

## Model choice

The comparison used the installed M2M100 translator. [Google MADLAD-400 3B](https://huggingface.co/google/madlad400-3b-mt) lists Apache 2.0. The [Nextcloud INT8 conversion](https://huggingface.co/Nextcloud-AI/madlad400-3b-mt-ct2-int8/tree/aa32bbdeba7880eff2096ec044cb155a340a9400) is a candidate for a future approved local comparison. [Meta's NLLB model card](https://huggingface.co/facebook/nllb-200-distilled-600M) describes research use and excludes production deployment from its intended use. Neither alternative was installed or measured.

## Evidence and limitations

The raw Turbo score probe applied the same gain and duration limits to local, unqueued floating-point inputs. There were 108 word edits over 676 words on 29 eligible read-development clips. No scores triggered refusal. The prior PCM16 browser pipeline and this raw probe are different measurements. Of 25 synthetic inputs with 25 edits across 130 words, three triggered refusal. Those three accounted for 11 edits across 15 words. A refusal is not a corrected transcript. False refusals remain possible. The diagnostic set informed the threshold, so these numbers are not independent validation.

An exploratory comparison on nine generated phrases gave 15 word edits with the current decoder, 17 with 200 ms leading padding and 16 with beam size three, each over 45 words. Neither change was retained. Six generated German examples produced 25 edits with Small and 10 with Turbo over 33 words. The optional preview adds German to the four prior Turbo sources. The browser comparison retains the prior selection for comparability and exercises German as a Small control.

The text probe reused 52 short inputs including the previous reserved panel. This data has now been used for diagnosis. It cannot serve as a holdout. Automated cue matches do not establish fidelity. The tests do not measure human naturalness, accents or actual conversation. No human votes were supplied. Use the existing private blind listening pack with fluent volunteers before considering a voice change.

On the 52 text cases, 48 outputs were unchanged and four were marked for review (two date issues, one number discrepancy and one unresolved instruction). Counts represent warnings, not confirmed errors. This reused panel has no independent bilingual verdict. A separate live Spanish input with a digit instead of its spelled form yielded a corrected purchase verb in French. The spelled form was held for review. This illustrates how sensitive translation remains to wording.

Five direct requests with generated speech on the preview confirmed the following behavior. One English-to-Urdu result lost a day and was shown with a warning, with no speech. The Urdu weather example triggered a repeat instead of a nonsensical English reply. The Spanish-to-French purchase instruction retained the intended verb. German Turbo recovered the day in the call request but the French phrasing and name were still imperfect. The ordinary English-to-Spanish control returned speech. These are diagnostic examples, not general success rates.

Tests use simulated translation failures for boundary cases and explicitly loaded local models for integration checks. Earlier probes ran concurrently, so no latency comparison is claimed. A first browser run counted repeat requests as unhandled failures. The updated harness verifies a low decoder score, a visible repeat message and no translation or speech call. It counts visible warnings separately from audio. One run timed out waiting for a text check during concurrent model work.

## Final verification

- 406 unit tests and 19 real integrations passed. The two new real integrations also passed on a separate rerun. Historical Phase 17 and the 17 Phase 18 journals verified.
- Muted Chrome rerun on 28 generated requests with the four-source Turbo comparison configuration returned 21 audio buffers, four displayed date warnings and three requests to repeat. All four warnings were English to Urdu. Two repeats were Urdu and one Vietnamese. The score observer confirmed that these three did not call translation or voice synthesis. The additional queued stream and Small reverse check passed.
- The Small neural comparison returned matching text and warning decisions across eSpeak and neural arms for 16 pairs. Five pairs were text-only, leaving 11 pairs with audio. Excluding held pairs changes the denominator. Do not compare those timings with the earlier 16-pair study.
- The final five-source preview was separately checked through loopback. No physical microphone or listener test was performed. This build trades some speech availability for explicit uncertainty. No claim of a release-ready translator.
