"""Offline comparison of one alignment experiment. Never loaded by the app."""
import argparse
from collections import Counter, defaultdict
from contextlib import closing
from copy import copy
from hashlib import sha256
import json
from pathlib import Path
import subprocess
from time import perf_counter
from types import ModuleType

import numpy as np
import regex

from integrations.capture_study import RATES, at_rate, browser, measure, negatives, speech, transitions, trial
from integrations.meaning_study import ROUTES, pcm, summary, synth
from v2v.conversation import generation_loop
from v2v.live import dev, errors, signal
from v2v.meaning import changes
from v2v import microphone
from v2v.microphone import RATE, LIMIT
from v2v.mt import chrf
from v2v.profiles import Profiles, translate
from v2v.whisper import features

BASE = "3ccfba812f3f5ebbd20ad5d23db5d99145c5a4f3"
RESERVED = "873db13c1db4c0d00f76185c8dcb931838faf3c14955a554889349d7fad20ae0"

# Ordered literal checks for the pinned private panel, specified before decoding.
# These positions are used after recognition only. Spelling variants count as misses.
CHECKS = [
    dict(negative=[0]),
    dict(negative=[0, 2], amount=[3, 4], name=[6]),
    dict(negative=[3]),
    dict(name=[0, 2], negative=[1], time=[5]),
    dict(decimal=[3], amount=[3, 4]),
    dict(repetition=[1, 2], negative=[3], number=[1, 4]),
    dict(name=[1], time=[3, 6], correction=[3, 4, 6]),
    dict(negative=[0], name=[3, 6], correction=[0, 3, 4, 6]),
    dict(time=[0, 3], negative=[5]),
    dict(decimal=[2], amount=[2, 3]),
    dict(negative=[0], repetition=[0, 1]),
    dict(name=[4, 10], negative=[5], correction=[4, 5, 10, 11]),
]


def literal(ref, hyp, checks):
    tokens = regex.compile(r"\d+(?:[.,:]\d+)*|[\p{L}\p{M}]+")
    expected = tokens.findall(ref.casefold())
    actual = tokens.findall(hyp.casefold())
    counts = Counter()
    for name, positions in checks.items():
        remaining = iter(actual)
        counts["tested_"+name] += 1
        counts["miss_"+name] += int(any(expected[i] not in remaining for i in positions))
    return counts


def baseline():
    # The only subsequent product change allowed in this isolated comparison
    # is the forward guard. Load the measured handler from the exact local tree.
    subprocess.run(["git", "diff", "--quiet", BASE, "--", "v2v", ":!v2v/microphone.py"], check=True)
    source = subprocess.check_output(["git", "show", BASE+":v2v/microphone.py"])
    module = ModuleType("v2v._measured_microphone")
    module.__package__ = "v2v"
    module.__file__ = microphone.__file__  # adjacent web assets checked above
    exec(compile(source, BASE+":v2v/microphone.py", "exec"), vars(module))
    return module


def align(x):
    """At 16 kHz put the first non-zero sample at 200 ms, or leave intact."""
    start = int(np.argmax(x != 0))
    lead = RATE // 5
    if not x[start] or start == lead or len(x) - start + lead > LIMIT // 2:
        return x
    if start > lead:
        return x[start - lead:]
    return np.pad(x, (lead - start, 0))


def aligned_view(stack):
    model = stack.models["small"]
    view = copy(stack)
    view.models = {"small": lambda x, lang: model(align(x), lang)}
    return view


def plain(text):
    return regex.sub(r"\p{P}+", " ", text).casefold().split()


def score(ref, hyp, src):
    counts = Counter(errors(ref, hyp))
    a, b = plain(ref), plain(hyp)
    counts.update({"plain_"+k: n for k, n in errors(" ".join(a), " ".join(b)).items()})
    flags = changes(ref, hyp, src)
    counts.update(n=1, critical=int(bool(flags)), blank=int(not hyp),
                  first=int(not b or a[0] != b[0]), last=int(not b or a[-1] != b[-1]))
    counts.update("cue_"+flag for flag in flags)
    return counts


def paired(results):
    before, after = results
    delta = Counter(improved=int(after["word_edits"] < before["word_edits"]),
                    worse=int(after["word_edits"] > before["word_edits"]))
    for k in ("critical", "first", "last", "blank", "mt_blank", "plain_word_edits"):
        delta["more_"+k] = int(after[k] > before[k])
        delta["less_"+k] = int(after[k] < before[k])
    delta.update("new_"+k for k in after if k.startswith("cue_") and not before[k])
    delta.update("new_"+k for k in after if k.startswith("miss_") and after[k] > before[k])
    delta.update("fixed_"+k for k in before if k.startswith("miss_") and before[k] > after[k])
    return delta


def emit(key, **values):
    print(key, json.dumps(values), flush=True)


def report(rows):
    # Score every first observation (including failures), use repeats for latency.
    grouped = defaultdict(list)
    for src, pair in rows:
        for group in ("all", src):
            grouped[group].append(pair)
    for group, pairs in sorted(grouped.items()):
        delta = Counter()
        for pair in pairs:
            delta.update(paired([r["counts"] for r in pair]))
        emit(group+"/paired", **delta)
        for name, arm in zip(("base", "aligned"), zip(*pairs)):
            counts = Counter()
            for row in arm:
                counts.update(row["counts"])
            refs = [item for row in arm for item in row.get("mt", [])]
            if refs:
                counts["chrf"] = chrf(refs)
            for prefix in ("", "plain_"):
                counts[prefix+"wer"] = round(100*counts[prefix+"word_edits"]/counts[prefix+"words"], 2)
                counts[prefix+"cer"] = round(100*counts[prefix+"char_edits"]/counts[prefix+"chars"], 2)
            emit(group+"/"+name, **counts, ms=summary([t for row in arm for t in row["times"]]),
                 repeats_ms=[summary([row["times"][i] for row in arm if len(row["times"])>i])
                             for i in range(2)])


class TokenLengths:
    """Observe completion without passing any score or expected text to ASR."""
    def __init__(self, native):
        self.native = native
        self.lengths = []

    def generate(self, *args, **kwargs):
        result = self.native.generate(*args, **kwargs)
        self.lengths.append(len(result[0].sequences_ids[0]))
        return result


def direct(stack, interpret):
    targets = defaultdict(list)
    for row in dev("speech_translation"):
        targets[row["source_id"]].append(row)
    model = copy(stack.models["small"])
    model.model = observed = TokenLengths(model.model)
    base = copy(stack)
    base.models = {"small": model}
    models = (base, aligned_view(base))
    rows = []
    for i, row in enumerate(dev("asr")):
        x, src = signal(row), row["language"]
        if not 3200 <= len(x) <= LIMIT // 2 or np.max(np.abs(x)) < .003:
            continue
        refs = targets[row["source_id"]]
        assert len(refs) == 2 and all(r["language"] == src for r in refs)
        raw = pcm(x)
        pair = [dict(times=[]), dict(times=[])]
        for repeat in range(2):
            for j in ((0, 1) if (i+repeat)%2 else (1, 0)):
                calls = len(observed.lengths)
                start = perf_counter()
                item = interpret(models[j], raw, src, refs[0]["target_language"], True)
                result = pair[j]
                result["times"].append(perf_counter() - start)
                assert len(observed.lengths) == calls + 1
                hyp = item.get("source", "")
                first = item.get("target", "")
                if repeat:
                    assert (hyp, first) == result["seen"]
                    continue
                result["seen"] = (hyp, first)
                result["counts"] = score(row["transcript"], hyp, src)
                result["mt"] = []
                for index, ref in enumerate(refs):
                    dst = ref["target_language"]
                    out = first
                    if index or not first:
                        mt = translate(stack.mt, hyp, src, dst, retry=True) if hyp else None
                        if index:
                            out = mt["text"] if mt else ""
                        if not out:
                            result["counts"]["mt_blank"] += 1
                            emit("blank", aligned=j, src=src, dst=dst, error=mt and mt["error"],
                                 attempts=len(mt["attempts"]) if mt else 0, loop=bool(mt and generation_loop(mt["text"])),
                                 tokens=observed.lengths[-1], replacement="\ufffd" in hyp,
                                 suffix_match=plain(hyp)[-3:] == plain(row["transcript"])[-3:],
                                 source_words=len(hyp.split()),
                                 **result["counts"])
                    result["mt"].append((out, ref["translation"]))
        rows.append((src, pair))
        if len(rows) % 5 == 0:
            emit("progress", recordings=len(rows))
    assert len(rows) == 29
    emit("asr", calls=len(observed.lengths), longest=max(observed.lengths))
    report(rows)


def reference_diagnostic(stack):
    # Only the diagnostic translator receives these references. Never pass
    # them to microphone inference or use them to change model outputs.
    sources = {}
    for row in dev("asr"):
        x = signal(row)
        if 3200 <= len(x) <= LIMIT // 2 and np.max(np.abs(x)) >= .003:
            sources[row["source_id"]] = row["transcript"]
    raw, guarded = [], []
    for row in dev("speech_translation"):
        if row["source_id"] not in sources:
            continue
        result = translate(stack.mt, sources[row["source_id"]], row["language"],
                           row["target_language"], retry=True)
        text = result["text"]
        raw.append((text, row["translation"]))
        guarded.append(("" if generation_loop(text) else text, row["translation"]))
    assert len(raw) == 58
    for name, rows in (("raw", raw), ("loop_filtered", guarded)):
        emit(name, pairs=len(rows), chrf=chrf(rows), blanks=sum(not t for t, _ in rows))


def boundary(stack):
    model = stack.models["small"]
    counts = defaultdict(Counter)
    for src, _, script in ROUTES:
        x = np.frombuffer(pcm(synth(stack,src,script)), "<i2").astype("f") / 32768
        x *= min(8., .9 / float(np.max(np.abs(x))))
        # Holding the audio fixed, the feature extractor already right-pads
        # to 30 s. Check exact equality before attributing any change to ASR.
        assert np.array_equal(features(x), features(np.pad(x, (0, 3200))))
        previous = None
        for lead in (0, 320, 3200):
            shifted = np.pad(x, (lead, 0))
            assert np.array_equal(align(shifted), align(x))
            hyp, _ = model(shifted, src)
            key = str(lead//16)+"ms"
            counts[key].update(score(script, hyp, src))
            if previous is None:
                previous = hyp
            counts[key]["changed"] += int(hyp != previous)
        hyp, _ = model(align(x),src)
        counts["aligned"].update(score(script, hyp, src))
    for name, values in counts.items():
        emit(name, **values)


def probe_limit(stack):
    model = stack.models["small"]
    src, _, script = ROUTES[0]
    audio = synth(stack, src, script)
    prompt = ["<|startoftranscript|>", f"<|{src}|>", "<|transcribe|>", "<|notimestamps|>"]
    x = model.ct.StorageView.from_array(features(audio))
    full = model.model.generate(x, [prompt], beam_size=1, max_length=320)[0].sequences_ids[0]
    for limit in (6, 8):
        ids = model.model.generate(x, [prompt], beam_size=1, max_length=limit)[0].sequences_ids[0]
        emit("cap", limit=limit, prompt=len(prompt), ids=len(ids), uncapped=len(full),
             prefix=bool(ids and full[:len(ids)] == ids))


def fixtures(engine, path):
    data = path.read_bytes()
    if sha256(data).hexdigest() != RESERVED:
        raise ValueError("Unexpected reserved panel")
    for i, (src, dst, script) in enumerate(json.loads(data)):
        rate = RATES[i % 3]
        x = at_rate(speech(engine, src, script), rate)
        for level in (None, .006):
            wave = x if level is None else x*(level/np.max(np.abs(x)))
            yield level or "normal", src, dst, script, wave, rate, CHECKS[i]
    for kind, script, x in transitions(engine):
        yield kind, "en", "fr", script, at_rate(x, 48000), 48000, {}


def generated(stack, path, build):
    options = dict(scripts=[Path("v2v/web/mic.js").read_text()], build=build)
    rows = defaultdict(list)
    panel = list(fixtures(stack.voice, path))
    with browser(stack, **options) as base, browser(aligned_view(stack), **options) as aligned:
        trials = (base, aligned)
        for run in trials:
            controls = [trial(run, wave, rate, False)[0] for rate in RATES for _, wave in negatives(rate)]
            emit("controls", n=len(controls), false=sum(map(len, controls)))
        for i, (level, src, dst, script, wave, rate, checks) in enumerate(panel):
            pair = [dict(times=[]), dict(times=[])]
            for repeat in range(2):
                for j in ((0, 1) if (i+repeat)%2 else (1, 0)):
                    records, = trial(trials[j], wave, rate, True, src, dst)
                    result = pair[j]
                    if records:
                        result["times"].append(sum(r["ms"] for r in records)/1000)
                    values = [(r["start"], r["end"], r["text"], r["translated"]) for r in records]
                    if repeat:
                        assert result["seen"] == values
                        continue
                    result["seen"] = values
                    hyp = " ".join(r["text"] for r in records).strip()
                    counts = result["counts"] = score(script, hyp, src)
                    counts.update(literal(script, hyp, checks))
                    measure(records, wave, rate, script, src, counts, [], False)
                    counts["mt_blank"] = int(not records or not all(r["translated"] for r in records))
            key = "reserved" if level in ("normal", .006) else "edges"
            rows[key].append((src, pair))
            emit("case", level=level, src=src, rate=rate, **{
                name: result["counts"] for name, result in zip(("base","aligned"), pair)})
    for group, cases in rows.items():
        emit("panel", name=group)
        report(cases)
    # Run the actual guarded server separately. Compare the same waveforms
    # and count any rejection without attributing it to the alignment arm.
    verified = Counter()
    with browser(stack, scripts=options["scripts"]) as guarded:
        baseline_rows = rows["reserved"] + rows["edges"]
        for fixture, (_, pair) in zip(panel, baseline_rows, strict=True):
            _, src, dst, script, wave, rate, _ = fixture
            records, = trial(guarded, wave, rate, True, src, dst)
            values = [(r["start"], r["end"], r["text"], r["translated"]) for r in records]
            verified["changed"] += int(values != pair[0]["seen"])
            verified.update(score(script, " ".join(r["text"] for r in records), src))
            verified["mt_blank"] += int(not records or not all(r["translated"] for r in records))
    emit("guarded", **verified)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("direct", "boundary", "browser", "reference"))
    parser.add_argument("--cases", type=Path, default=Path("private/recognition-608bab1/reserved.json"))
    args = parser.parse_args()
    measured = baseline()
    with closing(Profiles("small")) as stack:
        if args.mode == "direct":
            direct(stack, measured.interpret)
        elif args.mode == "reference":
            reference_diagnostic(stack)
        elif args.mode == "boundary":
            probe_limit(stack)
            boundary(stack)
        else:
            generated(stack, args.cases, measured.build)
