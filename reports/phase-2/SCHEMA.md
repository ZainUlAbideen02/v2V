# Private evaluation manifest v1

Each line in manifest.jsonl is one UTF-8 JSON object. No byte order mark. Keys sorted, compact separators, one LF per row. IDs and SHA-256 digests are lowercase hex. Records are sorted by id. Only aggregates leave the local tree.

| Required keys | Rules |
|---|---|
| version, id | Integer 1 and SHA-256 of the compact JSON array [dataset, revision, task, alignment, locale, target_locale, source_id] plus LF. |
| dataset, revision, license, provenance | google/fleurs, pinned Git SHA, CC BY 4.0 URL and documented identifier schema URL. The pinned range and index hashes are also copied to private sources.json. |
| original_split, split | dev or test, unchanged. The independent quarantine.jsonl has only original_split, split set to quarantine, locale, source_id and reason for each excluded complete member. No training examples. |
| task, reference, verification | asr uses human_read. mt and speech_translation use human_multiway. source_id_checked means the ID and provenance checks succeeded. It carries no human quality judgment from this project. |
| alignment, source_id, speaker | Common prompt identifier, then locale-qualified original recording key for speech or prompt identifier for text. Speaker is null when unknown. Only an established pseudonymous speaker or group may fill it. |
| locale, language, transcript | Source locale and language tag from ur_pk/ur, vi_vn/vi, en_us/en. transcript is the unmodified nonblank raw prompt, including for text-only source sentences. |
| target_locale, target_language, translation | All null for asr. Required nonblank target text and a distinct supported locale and tag for the other two tasks. |
| audio | Null for mt. Otherwise an object as described below. A speech_translation record links exactly one existing ASR clip and matching transcript to one target. |
| tags, tag_origin | lexical-v1. Each source-side category is provisional or unknown. Decimal digits, question marks and a small language-specific negation list are provisional indicators. Names, directions, corrections, mixed speech and noise remain unknown. No negative label implies verified absence. |

Audio fields are path (snapshot-relative audio/&lt;source_sha256&gt;.wav), source_sha256 (unchanged RIFF bytes), decoded_sha256 (mono little-endian float32 samples without a header), frames, rate in Hz, channels, seconds, format (float32 or pcm16), and transformations (empty array). PCM16 comparison divides by 32768. Original FLEURS recordings are all float32. No resampling. Parser checks RIFF bounds, alignment, rate, byte rate, channels, encoding, fact count where present, exact TSV sample count, finite samples and duration within one sample of frames/rate. Reject outside 0.25–30 s, RMS below 0.0001, absolute peak above 1 or at least 0.1% of samples at magnitude 0.999 or higher. These are technical screens, not listening tests.

## Selection and verification

Hash the compact JSON array [1729, candidate] plus LF, using the original filename for audio and shared ID for text. Select by ascending digest then candidate. For each split choose ten shared text IDs and ten distinct eligible recordings per language with different prompts within each language. Directions share their parent ID. A missing locale excludes the corresponding candidate from this balanced pilot. A clip may link to two target languages without counting twice as captured speech.

Before accepting splits, reject ambiguous references and conflicting prompt assignments in the indexes. Compare normalized strings in memory only, using NFC, case folding and collapsed whitespace. Preserve digits, punctuation, words and diacritics in the raw fields. Join shared IDs, normalized prompts, known speaker keys, source hashes and decoded hashes into connected components. Every component must belong to exactly one original split. The final audit rejects duplicate IDs and duplicate ASR clips and verifies derived links. No split reassignment is allowed.

Offline commands reconstruct the selection from hash-pinned inputs, compare every file byte for byte to the stored snapshot, then revalidate and audit the parsed records. A missing or damaged input, unverifiable link, unsafe audio path, duplicate, conflicting group, empty result or failed certification returns nonzero. Each file is written atomically. Existing snapshot bytes are checked and preserved. Build timestamps live in separate run files. The digest directory can be reconstructed offline from the cached inputs alone.
