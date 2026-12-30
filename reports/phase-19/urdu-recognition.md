# Phase 19 · Urdu recognition and response speed

2026-12-30 UTC · This experiment starts from the MADLAD comparison branch. It targets the microphone recognizer before translation. The existing translator and voice defaults remain unchanged.

## Change

Turbo recognition remains the fast forward model for selected input languages. Turbo already rejects low-confidence completions using its local screening threshold. For Urdu only, an empty Turbo transcript now makes one attempt with the already-loaded Whisper Small model. A successful fallback is labeled `small-fallback` in the local response. If both models fail, the app asks the speaker to repeat. Normal Turbo requests do not run Small and keep their previous latency.

This is an uncertainty fallback. It does not claim that Small is better for every Urdu phrase. The model is reused from the existing `Profiles("small")` instance, so the fallback does not download or initialize another model.

## Evidence

On three generated Urdu phrases, Turbo produced these outputs.

| Reference | Turbo | Small fallback |
|---|---|---|
| آج موسم بہت اچھا ہے۔ | آج مو سمبابو پا شاہے | آج موسم بہت بچا |
| میرا نام علی ہے۔ | میرا آملی سے | میتاہمیلیت |
| مجھے پانی چاہیے۔ | مجھے پالی چاہیے | مجھے پالی چاہئے |

The fallback was selected only when Turbo's score screened the result as uncertain. Small was closer on the weather sentence and had comparable errors on the other two. Beam sizes two and three did not improve these Urdu examples, so no wider beam was enabled.

The earlier 29-recording study remains the larger recognition result. Turbo reduced development word edits from 188 to 109 over 676 words. Its Urdu development rows improved from 85 to 53 edits over 186 words. Those recordings had no low-confidence fallback cases. The new fallback addresses a separate failure mode found in generated Urdu input. It has not yet been validated on a fresh human Urdu recording set.

## Speed boundary

Normal Turbo requests are unchanged. Only low-confidence Urdu requests pay the additional Small recognition call. In the local synthetic probe, the fallback took about the time of one additional Small pass. If both models fail, no translation or speech synthesis is started. Response metadata identifies `turbo`, `small-fallback` or the normal configured model for local diagnostics.

## Browser verification

The muted Turbo browser suite exercised 28 generated requests. It recorded two Urdu requests using `small-fallback`, one Vietnamese low-score repeat, and four existing English-to-Urdu date warnings. The fallback requests made two recognizer calls and then proceeded through translation and voice synthesis. The repeat request did not call translation or speech. The complete harness reported 33 forward recognizer calls, including the two fallback calls, and one Small reverse check. This is generated-media evidence and does not replace physical Urdu speech testing.

## Verification

- 100 focused microphone, fidelity and MADLAD tests passed after the fallback change.
- 444 unit tests passed. The focused real fidelity integration passed, and the muted Turbo browser suite passed with the fallback instrumentation.
- No physical microphone, playback or human listening was used.
- Model outputs above are generated-speech probes. They are not independent conversational evidence.

Rollback is the previous commit. The fallback can also be disabled by omitting `--turbo-for`, which returns to the normal Small microphone configuration.
