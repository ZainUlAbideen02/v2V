"""Paired local development scoring, separate from production selection."""
import json,time
from pathlib import Path
from collections import defaultdict,Counter
import numpy as np
import psutil
from .audit_runs import require,stats
from .measure import millis
from .live import dev,signal,errors,edits
from .acquire import atomic,encode
from .whisper import Whisper
from .upgrade import Small
from .cascade import Causal,CheckedModel
from .mt import Translator,chrf
from .audio import frames

ROOT=Path("private/phase-13-17")

class Retry(CheckedModel):
    def __init__(self,model):
        super().__init__(model)
        self.retry=False
    def translate_batch(self,*args,**kwargs):
        self.retry=False
        try:
            return super().translate_batch(*args,**kwargs)
        except ValueError as exc:
            if str(exc)!="cap":
                raise
            self.retry=True
            kwargs.update(beam_size=2,no_repeat_ngram_size=4)
            return super().translate_batch(*args,**kwargs)

def recognize(model,x,lang,stride):
    t=millis()
    if not stride:
        text,_=model(x,lang)
        return dict(text=text,ms=millis()-t,events=[])
    r=Causal(model,"dev",lang,stride)
    events=[]
    for i,f in enumerate(frames(x,16000)):
        events.extend(r.push(f,i*320))
    events.extend(r.flush())
    return dict(text=" ".join(e["text"] for e in events if e["kind"]=="asr_final").strip(),
                ms=millis()-t,events=events)

def run():
    path=ROOT/f"quality-{time.time_ns()}.json"
    rows=[]
    for name,cls in [("tiny",Whisper),("small",Small)]:
        model=cls()
        try:
            model(np.zeros(16000,"f"),"en")
            for i,r in enumerate(dev("asr")):
                for stride in (0,4):
                    rows.append(dict(task="asr",config=name+str(stride),key=r["id"],
                        **recognize(model,signal(r),r["language"],stride)))
                if i%5==4:
                    print(name,i+1,flush=True)
                    atomic(path,encode(rows))
        finally:
            model.close()
    mt=Translator()
    mt.model=Retry(mt.model)
    try:
        mt("A quiet day.","en","vi")
        for config in ("clean","tiny4","small4"):
            index={(r["source_id"],r["alignment"]):r["id"] for r in dev("asr")}
            out={r["key"]:r["text"] for r in rows if r["task"]=="asr" and r["config"]==config}
            for i,r in enumerate(dev("mt" if config=="clean" else "speech_translation")):
                source=r["transcript"] if config=="clean" else out[index[r["source_id"],r["alignment"]]]
                start=millis()
                mt.model.retry=False
                error=None
                try:
                    value=mt(source,r["language"],r["target_language"])
                except ValueError as exc:
                    error=str(exc)
                    value=""
                rows.append(dict(task="mt",config=config,key=r["id"],text=value,ms=millis()-start,
                                 retry=mt.model.retry,error=error))
                if i%10==9:
                    print(config,i+1,flush=True)
                    atomic(path,encode(rows))
    finally:
        mt.close()
    print(path.name,psutil.Process().memory_info().rss)

def summary(rows):
    refs={r["id"]:r for task in ("asr","mt","speech_translation") for r in dev(task)}
    groups=defaultdict(list)
    seen=set()
    for r in rows:
        ref=refs[r["key"]]
        name=r["task"]+"/"+r["config"]
        require((name,r["key"]) not in seen and r["ms"]>=0)
        seen.add((name,r["key"]))
        tag=ref["language"]
        if r["task"]=="mt":
            tag+="-"+ref["target_language"]
        for group in ("all",tag):
            groups[name+"/"+group].append((r,ref))
    result={}
    for key,items in groups.items():
        m=dict(n=len(items),time=stats([r["ms"] for r,_ in items]),empty=sum(not r["text"] for r,_ in items))
        if key.startswith("asr"):
            totals=Counter()
            first=[]
            stable=[]
            for r,ref in items:
                t=ref["transcript"]
                totals.update(errors(t,r["text"]))
                totals["raw_errors"]+=edits(t.split(),r["text"].split())
                totals["raw_words"]+=len(t.split())
                totals["raw_chars"]+=len(t)
                totals["raw_char_edits"]+=edits(t,r["text"])
                totals["conflicts"]+=sum(e.get("conflict",False) for e in r["events"])
                for arr,pred in [(first,lambda e:e["kind"]=="asr_partial" and e["text"]),
                                 (stable,lambda e:e.get("stable_text"))]:
                    hits=[e["ms"] for e in r["events"] if pred(e)]
                    if hits:arr.append(hits[0])
            m.update(totals=totals,wer=totals["word_edits"]/totals["words"],
                     cer=totals["char_edits"]/totals["chars"],partial=stats(first),stable=stats(stable),
                     rtf=sum(r["ms"] for r,_ in items)/sum(ref["audio"]["seconds"]*1000 for _,ref in items))
        else:
            m.update(chrf=chrf([(r["text"],ref["translation"]) for r,ref in items]),
                greedy=chrf([("" if r["retry"] else r["text"],ref["translation"]) for r,ref in items]),
                caps=sum(r["retry"] for r,_ in items))
        result[key]=m
    require(len(rows)==300 and all(result["asr/"+c+"/all"]["n"]==30 for c in ("tiny0","tiny4","small0","small4"))
            and all(result["mt/"+c+"/all"]["n"]==60 for c in ("clean","tiny4","small4")))
    return result

if __name__=="__main__":
    run()
