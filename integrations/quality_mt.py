"""Aggregate-only translation controls. No prompt or future words enter recognition."""
from collections import defaultdict
from copy import copy
import json
from pathlib import Path
from time import perf_counter

import numpy as np

from v2v.conversation import generation_loop
from v2v.meaning import changes
from v2v.mt import chrf
from v2v.profiles import translate


class BeamTwo:
    def __init__(self, model):
        self.model = model

    def translate_batch(self, *args, **options):
        options["beam_size"] = 2
        return self.model.translate_batch(*args, **options)


class Comparisons:
    def __init__(self, mt):
        wider = copy(mt)
        wider.model = copy(mt.model)
        wider.model.model = BeamTwo(mt.model.model)
        self.models = mt, wider
        self.results = defaultdict(list)

    def add(self, group, arm, src, dst, ref, output, ms):
        text = "" if generation_loop(output) else output
        self.results[group, src, dst, arm].append(
            (text, ref, bool(changes(ref, text, dst)), ms))

    def compare(self, group, src, dst, text, ref, index):
        for j in (index%2, 1-index%2):
            start = perf_counter()
            target = translate(self.models[j], text, src, dst, retry=True)["text"]
            self.add(group, ("reference","beam2")[j], src, dst, ref, target,
                     (perf_counter()-start)*1000)

    def reserved(self):
        panel = json.loads(Path("private/sprint/reserved.json").read_text())
        for i,row in enumerate(panel):
            for a,b in (("en","ur"),("ur","en"),("vi","ur"),("ur","vi"),("en","vi"),
                        ("vi","en"),("es","fr"),("fr","de"),("de","es")):
                self.compare("fresh", a, b, row[a], row[b], i)

    def report(self):
        for key,rows in sorted(self.results.items()):
            targets, refs, flags, times = zip(*rows)
            original = self.results[key[:3]+("reference",)]
            print("MT", *key, len(rows), chrf(list(zip(targets,refs))), targets.count(""),
                  sum(flags), sum(f and not old[2] for f,old in zip(flags,original)),
                  *np.rint(np.percentile(times,[50,95])).astype(int), flush=True)
