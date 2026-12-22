"""Local evaluation schema, strict RIFF decoding and connected split checks."""
import re
import struct
import unicodedata
from collections import defaultdict
from pathlib import Path

import numpy as np

from .acquire import LOCALES, REV, SPLITS, encode, sha

LICENSE = "https://creativecommons.org/licenses/by/4.0/"
ORIGIN = "https://www.tensorflow.org/datasets/catalog/xtreme_s"
VERSION = 1
NEGATION = {"ur": ("نہیں", "نہ", "مت"), "vi": ("không", "chẳng", "chưa"),
            "en": ("not", "no", "never")}


class Invalid(ValueError):
    """Only fixed diagnostic labels belong in public output."""


def require(ok, reason):
    if not ok:
        raise Invalid(reason)


def wav(blob, expected_frames, rate=16000):
    """Decode mono PCM16 or IEEE float32. Preserve the original container."""
    require(len(blob) >= 44 and blob[:4] == b"RIFF" and blob[8:12] == b"WAVE"
            and int.from_bytes(blob[4:8], "little") + 8 == len(blob), "invalid RIFF")
    pos, chunks = 12, {}
    while pos < len(blob):
        require(pos + 8 <= len(blob), "truncated header")
        key, length = struct.unpack_from("<4sI", blob, pos)
        pos += 8
        require(pos + length <= len(blob), "truncated payload")
        if key in (b"fmt ", b"data", b"fact"):
            require(key not in chunks, "repeated chunk")
            chunks[key] = blob[pos:pos + length]
        pos += length + length % 2
    fmt = chunks.get(b"fmt ", b"")
    data = chunks.get(b"data", b"")
    require(pos == len(blob) and len(fmt) >= 16 and data, "missing audio")
    codec, channels, hz, speed, width, bits = struct.unpack_from("<HHIIHH", fmt)
    require(hz == rate == 16000 and channels == 1, "rate or channels")
    require((codec, bits) in ((1, 16), (3, 32)) and width == bits // 8
            and speed == width * hz and len(data) % width == 0, "unsupported format")
    frames = len(data) // width
    require(frames == expected_frames, "frame mismatch")
    if b"fact" in chunks:
        require(int.from_bytes(chunks[b"fact"][:4], "little") == frames, "fact mismatch")
    seconds = frames / hz
    require(0.25 <= seconds <= 30, "abnormal duration")
    x = (np.frombuffer(data, "<i2").astype("<f4") / 32768 if codec == 1
         else np.frombuffer(data, "<f4"))
    require(np.isfinite(x).all(), "nonfinite")
    require(np.max(np.abs(x)) <= 1 and np.mean(np.abs(x) >= .999) < .001, "clipping")
    require(np.mean(x.astype(float) ** 2) >= 1e-8, "silence")
    return dict(source_sha256=sha(blob), decoded_sha256=sha(x.astype("<f4").tobytes()),
                frames=frames, rate=hz, channels=channels, seconds=seconds,
                format="pcm16" if codec == 1 else "float32", transformations=[])


def normalized(text):
    return " ".join(unicodedata.normalize("NFC", text).casefold().split())


def tags(text, lang):
    tokens = set(re.findall(r"\w+", normalized(text)))
    evidence = {"number": any(c.isdecimal() for c in text),
                "question": any(c in text for c in "?؟"),
                "negation": bool(tokens.intersection(NEGATION.get(lang, ())))}
    return {name: "provisional" if evidence.get(name) else "unknown"
            for name in ("number", "question", "negation", "name", "direction",
                         "correction", "mixed_speech", "noise")}


def row_id(row):
    return sha(encode([row[k] for k in ("dataset", "revision", "task", "alignment",
                                        "locale", "target_locale", "source_id")]))


def row(task, split, align, locale, text, target=None, translation=None,
        audio=None, source_id=None, speaker=None):
    lang = LOCALES[locale]
    item = dict(version=VERSION, dataset="google/fleurs", revision=REV, license=LICENSE,
                provenance=ORIGIN, original_split=split, split=split, task=task,
                alignment=align, locale=locale, language=lang, transcript=text,
                target_locale=target, target_language=LOCALES.get(target),
                translation=translation, audio=audio, source_id=source_id or align,
                speaker=speaker, reference="human_read" if task == "asr" else "human_multiway",
                verification="source_id_checked", tags=tags(text, lang),
                tag_origin="lexical-v1")
    item["id"] = row_id(item)
    return item


def nonblank(x):
    return isinstance(x, str) and bool(x.strip())


def validate(item, folder):
    r = item
    fields = ("version dataset revision license provenance original_split split task "
              "alignment locale language transcript target_locale target_language "
              "translation audio source_id speaker reference verification tags tag_origin id")
    require(isinstance(r, dict) and set(r) == set(fields.split()), "invalid record fields")
    task = r["task"]
    require(task in ("asr", "mt", "speech_translation"), "unknown task")
    require(r["version"] == VERSION and r["dataset"] == "google/fleurs"
            and r["revision"] == REV and r["license"] == LICENSE
            and r["provenance"] == ORIGIN and r["verification"] == "source_id_checked",
            "invalid provenance")
    require(r["original_split"] == r["split"] and r["split"] in SPLITS, "split mismatch")
    require(nonblank(r["alignment"]) and nonblank(r["source_id"])
            and r["id"] == row_id(r), "invalid identifier")
    require(r["locale"] in LOCALES and r["language"] == LOCALES[r["locale"]]
            and nonblank(r["transcript"]), "invalid source")
    require(r["tags"] == tags(r["transcript"], r["language"])
            and r["tag_origin"] == "lexical-v1", "invalid tags")
    if task == "asr":
        require(r["target_locale"] is None and r["target_language"] is None
                and r["translation"] is None and r["reference"] == "human_read", "ASR fields")
    else:
        require(r["target_locale"] in LOCALES and r["target_language"] != r["language"]
                and LOCALES[r["target_locale"]] == r["target_language"]
                and nonblank(r["translation"]) and r["reference"] == "human_multiway",
                "invalid translation")
    a = r["audio"]
    if task == "mt":
        require(a is None and r["speaker"] is None, "unexpected audio")
        return
    require(r["speaker"] is None or nonblank(r["speaker"]), "invalid speaker")
    audio_fields = ("path source_sha256 decoded_sha256 frames rate channels seconds "
                    "format transformations")
    require(isinstance(a, dict) and set(a) == set(audio_fields.split()), "invalid audio fields")
    require(a["path"] == f"audio/{a['source_sha256']}.wav"
            and re.fullmatch("[a-f0-9]{64}", a["source_sha256"]), "unsafe audio path")
    path = folder / a["path"]
    require(path.resolve().is_relative_to(folder.resolve()) and not path.is_symlink(),
            "unsafe audio path")
    measured = wav(path.read_bytes(), a["frames"], a["rate"])
    require(abs(measured.pop("seconds") - a["seconds"]) <= 1 / a["rate"], "duration mismatch")
    require(all(a[k] == v for k, v in measured.items()), "audio mismatch")


def audit(rows, certify=False):
    """Union all shared keys before admitting any component to a split."""
    require(rows, "empty manifest")
    parent = list(range(len(rows)))
    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    keys, seen, clips, spoken, prompts = {}, set(), {}, set(), {}
    splits, audio_splits, speakers = set(), set(), set()
    unknown = 0
    for i, r in enumerate(rows):
        require(r["id"] not in seen, "duplicate id")
        seen.add(r["id"])
        splits.add(r["split"])
        group = [("alignment", r["alignment"])]
        for lang, text in ((r["language"], r["transcript"]),
                           (r["target_language"], r["translation"])):
            if lang is None:
                continue
            value = normalized(text)
            key = (lang, r["alignment"])
            require(prompts.setdefault(key, value) == value, "inconsistent reference")
            group.append(("prompt", value))
        if r["audio"]:
            audio_splits.add(r["split"])
            speaker = r["speaker"]
            if speaker is None:
                unknown += r["task"] == "asr"
            else:
                speakers.add(speaker)
                group.append(("speaker", speaker))
            for field in ("source_sha256", "decoded_sha256"):
                key = (field, r["audio"][field])
                group.append(key)
                if r["task"] == "asr":
                    require(key not in clips, "duplicate clip")
                    clips[key] = r["id"]
            if r["task"] == "asr":
                prompt = (r["language"], normalized(r["transcript"]))
                require(prompt not in spoken, "repeated spoken prompt")
                spoken.add(prompt)
        for key in group:
            parent[find(i)] = find(keys.setdefault(key, i))

    components = defaultdict(set)
    for i, r in enumerate(rows):
        components[find(i)].add(r["split"])
    require(all(len(s) == 1 for s in components.values()), "cross-split component")
    originals = {r["source_id"]: r for r in rows if r["task"] == "asr"}
    require(len(originals) == sum(r["task"] == "asr" for r in rows), "duplicate source")
    for r in rows:
        if r["task"] == "speech_translation":
            original = originals.get(r["source_id"])
            require(original and all(original[k] == r[k] for k in
                    ("audio", "language", "transcript", "speaker", "split", "alignment")),
                    "unlinked speech reference")
    distinct = len(splits) > 1
    speaker_ok = len(audio_splits) > 1 and unknown == 0 and bool(speakers)
    if certify:
        require(speaker_ok, "speaker certification unavailable")
    return dict(components=len(components), duplicate_clips=0 if originals else None,
                content_overlap=0 if distinct else None,
                speaker_count=len(speakers) if speakers else None,
                unknown_speaker_clips=unknown, speaker_overlap=0 if speaker_ok else None,
                speaker_certified=speaker_ok, cross_split="checked" if distinct else "unavailable")
