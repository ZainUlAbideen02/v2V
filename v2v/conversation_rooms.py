"""Extend the existing ephemeral rooms with per-speaker replay preferences."""
from .cascade import signal
from .conversation import run

# No device grant issuer exists in this build. Clients can inspect these stages
# or withdraw their ephemeral replay authorization, never issue a device grant.
STAGES={
    "capture":"Owner approval, two participant grants and reviewed device adapter required",
    "local transcript":"Requires capture clearance and a separate transcription grant",
    "translated captions":"Requires separate consent for each direction",
    "generic listening":"Requires listening clearance and independent playback consent",
    "live translation":"Requires timing, linguistic and device clearance for both participants",
}


def install(rooms,observe=None,fixtures=None):
    """Bind to the transport's original Rooms instance to keep one membership lock."""
    base=rooms.command
    stack=rooms.stack
    recordings={lang:[r for r in rooms.items if r["language"]==lang] for lang in rooms.sources}

    if fixtures:
        # Harness-owned arrays only. There is no upload path or file selector.
        recordings={lang:[dict(id="generated-"+lang)] for lang in fixtures}
        rooms.sources=sorted(recordings)
        rooms.default=next((a,b) for a in rooms.sources for b in rooms.sources
                           if a!=b and stack.reg.route(a,b)["available"])

    def command(op,key="",profile=None,retry=None,sample=None,detector=None,**args):
        with rooms.lock:
            rooms.expire()
            if op in ("create","solo","join","change"):
                previous=rooms.members.get(key,{}) if op=="change" else {}
                options=dict(profile=profile if profile is not None else previous.get("profile",stack.default),
                             retry=retry if retry is not None else previous.get("retry",False),
                             sample=sample if sample is not None else previous.get("sample","0"),
                             detector=detector if detector is not None else previous.get("detector",False))
                if options["profile"] not in stack.models:
                    raise ValueError("Choose an installed recognition model. No automatic fallback")
                if type(options["retry"])!=bool or type(options["detector"])!=bool:
                    raise ValueError("Choose valid controls")
                if options["sample"] not in {str(i) for i in range(len(recordings.get(args.get("src"),[])))}:
                    raise ValueError("Choose a valid development clip")
            elif any(v is not None for v in (profile,retry,sample,detector)):
                raise ValueError("Choose Apply changes before sending")
            if op in ("grant","capture","listen","live"):
                raise ValueError("Local supervised devices unavailable")
            if op=="revoke":
                op="leave"
            result=base(op,key=key,**args)
            if result:
                m=rooms.members[result["key"]]
                if op in ("create","solo","join","change"):
                    m.update(options)
                result.update(profile=m["profile"],retry=m["retry"],sample=m["sample"],
                              detector=m["detector"],epoch=m["epoch"],delivery=False,grants=[])
            return result

    def worker(key,speaker,src,targets,only_text,caption_targets,stop,audience):
        status="complete"

        def send(e):
            with rooms.lock:
                if stop.is_set():
                    return
                for k,epoch in audience.items():
                    peer=rooms.members.get(k)
                    if not peer or peer["epoch"]!=epoch or e.get("dst",peer["dst"])!=peer["dst"]:
                        continue
                    f=peer["feeds"][speaker]
                    kind=e["kind"]
                    if peer["text"] and kind in ("pcm","playable","consumed"):
                        continue
                    f.update(profile=e["profile"],generation=e["generation"],stage=kind,ms=round(e["ms"]),
                             delivery=False,scheduled=scheduled)
                    if kind=="asr":
                        f.update(source=e["text"],stable=e["stable"],conflict=e["conflict"])
                    elif kind=="mt":
                        f.update(target=e["text"],final=e["final"],error="",retried=len(e["attempts"])>1)
                    elif kind=="decision":
                        f.update(reason=e["reason"],debt=round(e["debt"]),conflict=e["conflict"] or f.get("conflict",False))
                    elif kind=="input_end":
                        f.update(end=e["ms"])
                    elif kind=="failure":
                        f.update(error=e["error"])
                        if e["error"]!="render_failed":
                            f.update(target="",final=False)
                    elif kind=="consumed":
                        play=plays[e["decision"]]
                        f.setdefault("playable",round(play["ms"]))
                        f.update(samples=f.get("samples",0)+e["samples"],drain=round(e["virtual_end"]),
                                 verified=e["verified"],candidate=f.get("candidate",False) or e["eligible"])
                        f["early"]=f.get("early",False) or (e["eligible"] and
                            play["ms"]<scheduled and play["released"]<len(x))

        try:
            with rooms.lock:
                if stop.is_set():return
                owner=rooms.members[key]
                opts={k:owner[k] for k in ("profile","retry","sample","detector","epoch")}
            clip=recordings[src][int(opts["sample"])]
            x=fixtures[src] if fixtures else signal(clip)
            scheduled=len(x)/16
            plays={}
            def dispatch(e):
                if e["kind"]=="playable":
                    plays[e["decision"]]=e
                send(e)
            result=run(stack,x,src,targets,profile=opts["profile"],retry=opts["retry"],
                       calibrated=opts["detector"],speaker=speaker,generation=opts["epoch"],
                       caption_targets=caption_targets,stop=stop,send=dispatch)
            with rooms.lock:
                if not stop.is_set():
                    for k in audience:
                        f=rooms.members[k]["feeds"][speaker]
                        f.update(backlog=round(result["queue"]["backlog"]),coalesced=result["queue"]["coalesced"])
                    rooms.runs.append(dict(src=src,targets=targets,profile=result["profile"],
                        listeners=len(audience),asr=result["calls"],elapsed=result["elapsed"],
                        mt=sum(e["kind"]=="mt" for e in result["events"]),
                        pcm=sum(e["kind"]=="consumed" for e in result["events"])))
                    rooms.runs=rooms.runs[-32:]
                    if observe:observe(result,clip["id"])
        except InterruptedError:
            status="cancelled"
        except Exception as exc:
            status="error"
            with rooms.lock:
                if not stop.is_set():
                    for k in audience:
                        rooms.members[k]["feeds"][speaker].update(
                            error="overload" if isinstance(exc,BufferError) else "inference_failed",stage="error")
        finally:
            with rooms.lock:
                rooms.active.pop(key,None)
                if key in rooms.members and not stop.is_set():
                    rooms.members[key]["state"]=status

    rooms.command=command
    rooms.worker=worker
    return {k:len(v) for k,v in recordings.items()}
