"""Matched retranslation comparisons. Never feed references to inference."""
import json
import time
from pathlib import Path
from .live import dev, units, common
from .measure import millis, read, save
from .mt import Policy, Translator

CONFIG = dict(device="cpu", precision="int8_float32", threads=4, model="M2M100-418M",
              warmups=1, beam=1, max_input=512, max_output=256, k=4, min_context=12,
              max_wait_ms=3000, simulated_ms_per_grapheme=65, seed=1729)


def schedule(text):
    sequence = units(text)
    n = len(sequence)
    for pos in sorted({max(1,n//3),max(1,2*n//3),n}):
        prefix = "".join(sequence[:pos])
        yield prefix,pos*65,pos,pos==n


def replay(trace):
    previous = ""
    for e in trace["events"]:
        if e["kind"] not in ("asr_partial","asr_final"):
            continue
        value = (previous+" "+e["text"]).strip()
        stable = (previous+" "+e["stable_text"]).strip()
        if e["kind"]=="asr_final":
            previous = value
        yield value,round(e["ms"]),len(units(common(value,stable))),False
    yield previous,round(trace["events"][-1]["ms"]),len(units(previous)),True


def translate(backend, key, src, dst, inputs, modes, pivot=None, paced=False):
    """Both policies observe identical inferences. Final-only consumes one request."""
    policies = {m:Policy(key,src,dst,"wait" if m=="wait" else "agreement") for m in modes}
    timelines = {m:[] for m in modes}
    begin = millis()
    cost = backlog = end = simulated = 0.
    last = None
    output = ""
    failures = calls = 0
    arrivals = []
    for text,end,covered,final in inputs:
        if paced:
            time.sleep(max(0,(begin+end-millis())/1000))
        tick = millis()
        if text != last:
            last = text
            try:
                output = backend(text,src,dst,pivot) if text.strip() else ""
            except (ValueError, RuntimeError):
                failures += 1
                output = ""
            calls += int(bool(text.strip()))
        duration = millis()-tick
        cost += duration
        simulated = max(end,simulated)+duration
        backlog = max(backlog, simulated-end)
        arrivals.append(dict(text=text, ms=end, compute_ms=duration))
        for mode, policy in policies.items():
            for e in policy.push(text,output,end,covered,final):
                e["scheduled_ms"] = simulated
                timelines[mode].append(e)
    for mode, p in policies.items():
        events = timelines[mode]
        commits = [e for e in events if e["kind"]=="commit"]
        tentatives = [e for e in events if e["kind"] in ("tentative","revise") and e["text"]]
        times = [0]+[e["source_end"] for e in commits]+[end]
        metrics = dict(compute_ms=cost, elapsed_ms=millis()-begin, attempts=p.count,
                       calls=calls, failures=failures, empty=int(not output), revisions=p.revision,
                       erased=p.erased, conflicts=int(p.conflicted), commits=len(commits),
                       deferred=sum(e["kind"]=="wait" for e in events),
                       first_actual_ms=commits[0]["ms"] if commits else None,
                       early=sum(e["kind"]=="commit" for e in events[:-2]),
                       commitment_coverage=len(units(p.fixed))/max(1,len(units(output))),
                       first_tentative_ms=tentatives[0]["scheduled_ms"] if tentatives else None,
                       first_commit_ms=commits[0]["scheduled_ms"] if commits else None,
                       first_coverage=commits[0]["covered"] if commits else None,
                       end_lag_ms=simulated-end, max_wait_ms=max(b-a for a,b in zip(times,times[1:])),
                       backlog_ms=backlog)
        yield dict(key=key, group=f"{mode}/{src}-{dst}", events=events, arrivals=arrivals,
                   output=output, pivot=pivot, metrics=metrics)


def run(quick=False):
    text_rows = list(dev("mt"))
    linked = list(dev("speech_translation"))
    asr = json.loads(Path("reports/phase-3/summary.json").read_bytes())["meta"]["run"]
    traces = read("asr",asr)["records"]
    index = {(r["source_id"],r["alignment"],r["group"].split("/")[1]):r for r in traces
             if r["group"].startswith("stride4/")}
    languages = sorted({r["language"] for r in text_rows})
    start = millis()
    backend = Translator()
    load = millis()-start
    try:
        tick = millis()
        backend("The sky is clear.","en","vi")
        warm = millis()-tick
        results = []
        for rows, natural in [(text_rows,False),(linked,True)]:
            seen = set()
            for r in rows:
                src,dst = r["language"],r["target_language"]
                if quick and (src,dst) in seen:
                    continue
                seen.add((src,dst))
                key = r["id"]
                if natural:
                    item = index[r["source_id"],r["alignment"],src]
                    trials = [(replay(item),["replay"],None)]
                else:
                    pivot = next(k for k in languages if k not in (src,dst))
                    schedule_all = list(schedule(r["transcript"]))
                    trials = [(schedule_all[-1:],["whole"],None),
                              (schedule_all,["wait","agreement"],None),
                              (schedule_all[-1:],["pivot"],pivot)]
                for inputs, modes, via in trials:
                    for record in translate(backend,key,src,dst,inputs,modes,via):
                        record["reference"] = r["translation"]
                        if natural:
                            record["asr_key"] = item["key"]
                            record["alignment"] = r["alignment"]
                        results.append(record)
                if len(results)%20==0:
                    print(json.dumps(dict(completed=len(results))),flush=True)
        if not quick:
            for i in range(7):
                def paced_inputs():
                    for j, s in enumerate(["It is sunny. ","It is sunny. a cool wind blows.",
                                           "It is sunny. a cool wind blows. we are here."]):
                        yield s, (j+1)*3000, len(units(s)), j==2
                results.extend(translate(backend,f"paced-{i}","en","vi",paced_inputs(),["paced"],paced=True))
        return save("mt",{**CONFIG,"asr_run":asr},results,load,warm,quick)
    finally:
        backend.close()


def demo(args):
    model = Translator()
    try:
        r = next(i for i in dev("mt") if args.source in (None,i["language"])
                 and args.target in (None,i["target_language"]))
        example = model(r["transcript"],r["language"],r["target_language"],args.pivot)
        return dict(nonempty=bool(example),source=r["language"],target=r["target_language"])
    finally:
        model.close()

