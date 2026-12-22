"""Reopen local PCM, verify trace provenance, clocks and frame accounting."""
import math

from .acquire import sha
from .evidence import require
from .synthesis import decode, metrics, originals, replay_inputs
from .voice import RATE


def check_row(row: dict, pcm: bytes) -> None:
    mode,lang = row["group"].split("/")
    require(sha(pcm)==row["pcm_sha256"])
    inputs = [e for e in row["inputs"] if e["kind"]=="commit"]
    ids = [e["span"] for e in inputs]
    require(ids and len(set(ids))==len(ids))
    expected = [ids[i:i+2] for i in range(0,len(ids),2)] if mode=="grouped" else [[s] for s in ids]
    require(len(row["requests"])==len(expected))
    require(all(math.isfinite(t) and t>=0 for t in row["lateness"]+row["requests"]))
    require(row["events"][-1]["kind"]==("cancel" if mode=="interrupt" else "finish"))
    samples = previous = enqueued = 0
    emitted = []
    tail = playable = None
    gaps = intentional = longest = high = 0
    sink = row["sink"]
    for i,e in enumerate(row["events"][:-1]):
        require(e["kind"]=="audio" and e["index"]==i and e["offset"]==samples)
        require(e["utterance"]==row["key"]+"/1" and e["lang"]==lang and e["rate"]==1000)
        require(e["hz"]==RATE and e["channels"]==1 and e["format"]=="s16le")
        require(previous<=e["produced_ms"]<=e["ms"]+.001 and 0<=e["active_ms"]<=e["produced_ms"])
        require(0<e["frames"]<=RATE//2 and e["span"]==e["spans"][0])
        if not emitted or emitted[-1]!=e["spans"]:
            emitted.append(e["spans"])
            require(e["produced_ms"]>=row["requests"][len(emitted)-1])
        require(e["spans"]==expected[len(emitted)-1])
        require(e["source_end"]==inputs[ids.index(e["spans"][-1])]["source_end"])
        previous = e["produced_ms"]
        require(e["enqueued_ms"]>=max(enqueued,e["ms"]))
        enqueued = e["enqueued_ms"]
        samples += e["frames"]
        if tail is None:
            queued = samples
            if samples>=RATE*80//1000:
                playable = enqueued
                tail = enqueued+samples*1000/RATE
        else:
            gap = max(0,enqueued-tail)
            pause = min(gap,max(0,e["source_end"]-tail)) if mode=="paced" else 0.
            intentional += pause
            gaps += gap-pause
            longest = max(longest,gap-pause)
            tail = max(tail,enqueued)+e["frames"]*1000/RATE
            queued = math.ceil((tail-enqueued)*RATE/1000-1e-7)
        if tail is not None:
            require(math.isclose(e["playout_ms"],tail-e["frames"]*1000/RATE,abs_tol=1e-5))
        high = max(high,queued)
    require(emitted==expected and samples*2==len(pcm) and sink["pending"]==0)
    require(sink["consumed"]+sink["discarded"]==samples and sink["consumed"]>0)
    require((sink["discarded"]>0)==(mode=="interrupt"))
    require(sink["high"]==high<=RATE//2 and sink["playable"]==playable)
    for key,value in (("underflow",gaps),("longest",longest),("intentional",intentional),("tail",tail)):
        require(math.isclose(sink[key],value,abs_tol=1e-5))
    if mode=="paced":
        require(row["elapsed"]>=60000 and row["elapsed"]>=sink["tail"]-1)
    require(metrics(row,pcm)==row["metrics"])


def check(data: dict) -> None:
    quick = data["meta"]["quick"]
    config, replay = replay_inputs(quick)
    require(data["meta"]["config"]==config)
    jobs = list(originals(quick))+replay
    require(len(jobs)==len(data["records"]))
    tickets = set()
    for r,(mode,lang,inputs) in zip(data["records"],jobs):
        require(r["inputs"]==inputs and r["key"]==inputs[0]["stream"])
        require(r["group"]==mode+"/"+lang and r["ticket"] not in tickets)
        tickets.add(r["ticket"])
        check_row(r,decode(r["ticket"]))
