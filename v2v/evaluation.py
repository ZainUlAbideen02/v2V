"""Reproducible, local FLEURS evaluation pilot. Only acquire --online uses HTTP."""
import argparse
import io
import json
import tarfile
import zlib
from collections import Counter, defaultdict
from datetime import datetime, timezone
from itertools import permutations
from pathlib import Path

from .acquire import (LIMIT, LOCALES, MIB, PREFIX, REV, ROOT, SPLITS, assets, atomic,
                      encode, resources, sha)
from .corpus import VERSION, Invalid, audit, normalized, require, row, validate, wav

SEED = 1729
QUOTA = 10


def ordered(items):
    return sorted(items, key=lambda x: (sha(encode([SEED, x])), x))


def index(path):
    files, text = {}, {}
    for line in path.read_text(encoding="utf-8").splitlines():
        align, filename, raw, _, _, frames, _ = line.split("\t")
        require(align.isdecimal() and filename == Path(filename).name and raw.strip()
                and filename not in files, "bad index")
        require(text.setdefault(align, raw) == raw, "ambiguous alignment")
        files[filename] = (align, int(frames))
    require(files, "empty index")
    return files, text


def complete_members(prefix):
    # The pinned range ends in a partial compressed stream. Only consume
    # complete members and never extract archive paths to the filesystem.
    limit = 64 * MIB
    data = zlib.decompressobj(31).decompress(prefix, limit)
    require(len(data) < limit, "inflation limit")
    with tarfile.open(fileobj=io.BytesIO(data), mode="r:") as archive:
        for member in archive:
            if member.offset_data + member.size > len(data):
                break
            if member.isfile():
                require(member.size < 4 * MIB, "oversized recording")
                yield Path(member.name).name, archive.extractfile(member).read()


def select(indices, recordings, quota=QUOTA):
    """Choose one clip per source prompt, one MT group per shared ID."""
    rows, chosen, excluded = [], {}, []
    seen_prompts, seen_alignments, seen_audio = {}, {}, set()
    for split in SPLITS:
        texts = {code: indices[split, code][1] for code in LOCALES}
        for code, lookup in texts.items():
            for align, text in lookup.items():
                require(seen_alignments.setdefault(align, split) == split, "index split overlap")
                key = normalized(text)
                require(seen_prompts.setdefault(key, (split, align)) == (split, align),
                        "repeated index prompt")
        shared = set.intersection(*(set(t) for t in texts.values()))
        require(len(shared) >= quota, "insufficient parallel references")
        for align in ordered(shared)[:quota]:
            for src, tgt in permutations(sorted(LOCALES), 2):
                rows.append(row("mt", split, align, src, texts[src][align], tgt, texts[tgt][align]))

        for src in sorted(LOCALES):
            files = indices[split, src][0]
            clips = recordings[split, src]
            assigned = set()
            for name in ordered(clips):
                blob = clips[name]
                reason = None
                if name not in files:
                    reason = "missing index"
                else:
                    align, frames = files[name]
                    try:
                        info = wav(blob, frames)
                    except Invalid as exc:
                        reason = str(exc)
                    else:
                        if info["decoded_sha256"] in seen_audio:
                            reason = "duplicate audio"
                        elif align in assigned:
                            reason = "repeated prompt"
                        elif align not in shared:
                            reason = "missing multiway ID"
                        elif len(assigned) >= quota:
                            reason = "outside quota"
                if reason:
                    excluded.append(dict(locale=src, original_split=split, source_id=name,
                                         split="quarantine", reason=reason))
                    continue
                assigned.add(align)
                seen_audio.add(info["decoded_sha256"])
                info["path"] = f"audio/{info['source_sha256']}.wav"
                chosen[info["path"]] = blob
                kwargs = dict(audio=info, source_id=f"{src}/{name}")
                rows.append(row("asr", split, align, src, texts[src][align], **kwargs))
                for tgt in sorted(set(LOCALES) - {src}):
                    rows.append(row("speech_translation", split, align, src, texts[src][align],
                                    tgt, texts[tgt][align], **kwargs))
            require(len(assigned) == quota, "insufficient eligible speech")
    return sorted(rows, key=lambda r: r["id"]), chosen, excluded


def derive(root):
    hashes = assets(root)
    inputs, recordings = {}, {}
    for split in SPLITS:
        for code in LOCALES:
            folder = root / REV / code
            inputs[split, code] = index(folder / f"{split}.tsv")
            clips = {}
            for name, blob in complete_members((folder / "audio" / f"{split}.tar.gz").read_bytes()):
                require(name not in clips, "duplicate archive entry")
                clips[name] = blob
            recordings[split, code] = clips
    return (*select(inputs, recordings), hashes)


def lines(items):
    return b"".join(encode(r) for r in items)


def summarize(rows, excluded, digest):
    groups = defaultdict(Counter)
    seconds, labels = Counter(), defaultdict(Counter)
    for r in rows:
        pair = r["language"] + ("-" + r["target_language"] if r["target_language"] else "")
        key = r["split"] + "/" + pair
        groups[r["task"]][key] += 1
        if r["task"] == "asr":
            seconds[key] += r["audio"]["frames"]
        for tag, state in r["tags"].items():
            labels[r["task"]][tag + "/" + state] += 1
    return dict(schema=VERSION, seed=SEED, revision=REV, manifest_sha256=digest,
                records=len(rows), counts=dict(groups), tags=dict(labels),
                asr_seconds={key: n / 16000 for key, n in seconds.items()},
                excluded=Counter(e["reason"] for e in excluded),
                leakage=audit(rows), fixtures=0, direct_translations=0)


def snapshot(root=ROOT, build=False, certify=False):
    rows, clips, excluded, hashes = derive(root)
    manifest = lines(rows)
    digest = sha(manifest)
    folder = root / f"v{VERSION}" / digest
    require(folder.resolve().is_relative_to(root.resolve()), "unsafe snapshot")
    files = {**clips, "manifest.jsonl": manifest, "quarantine.jsonl": lines(excluded),
             "sources.json": encode(hashes)}
    if build:
        audit(rows)
        for name, payload in files.items():
            path = folder / name
            require(path.resolve().is_relative_to(folder.resolve()), "unsafe snapshot member")
            if not path.exists():
                atomic(path, payload)
    for name, payload in files.items():
        path = folder / name
        require(path.resolve().is_relative_to(folder.resolve()) and not path.is_symlink()
                and path.read_bytes() == payload, "snapshot mismatch")
    parsed = [json.loads(line) for line in (folder / "manifest.jsonl").read_bytes().splitlines()]
    for item in parsed:
        validate(item, folder)
    audit(parsed, certify)
    result = summarize(parsed, excluded, digest)
    if build:
        now = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
        atomic(root / "runs" / f"{now}.json", encode({"utc": now, "digest": digest}))
    return result


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="action", required=True)
    commands.add_parser("inspect")
    commands.add_parser("acquire").add_argument("--online", action="store_true", required=True)
    for name in ("build", "validate", "verify", "summary"):
        commands.add_parser(name)
    commands.add_parser("audit").add_argument("--certify-speakers", action="store_true")
    args = parser.parse_args(argv)
    try:
        if args.action in ("inspect", "acquire"):
            if args.action == "acquire":
                assets(fetch=True)
            result = {"dataset": "google/fleurs", "license": "CC-BY-4.0",
                      "splits": SPLITS, "prefix_bytes": PREFIX,
                      "revision": REV, "transfer_limit": LIMIT, "locales": LOCALES,
                      "download_upper_bound": sum(n for _, n in resources()),
                      "cached": sum((ROOT / REV / key).exists() for key, _ in resources()),
                      "bytes_used": json.loads((ROOT / "bytes.json").read_bytes())
                      if (ROOT / "bytes.json").exists() else 0}
        else:
            result = snapshot(ROOT, args.action == "build", getattr(args, "certify_speakers", False))
            if args.action == "verify":
                saved = json.loads(Path("reports/phase-2/summary.json").read_bytes())
                require(encode(saved["pilot"]) == encode(result), "review summary mismatch")
            if args.action == "audit":
                result = result["leakage"]
            elif args.action != "summary":
                result = {k: result[k] for k in ("records", "manifest_sha256")}
        print(encode(result).decode().strip())
        return 0
    except Invalid as exc:
        print("Rejected:", exc)
    except Exception as exc:
        print("Failed:", type(exc).__name__, "Check pinned cache, local snapshot and transfer budget.")
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
