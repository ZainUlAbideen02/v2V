"""Cross-check isolated waveform trials and the real continuous journal."""
import json,sys
from pathlib import Path
from .audit_runs import ROOT,save,verify,require,sha,encode,stats
from .continuous import analyze
from .load_control import evaluate

def evidence():
    def load(name):
        return json.loads((ROOT/name).read_bytes())
    waveform=load("voice-controls.json")
    require(len(waveform)==16)
    require(len({(x["lang"],x["pitch"],x["rate"],x["separate"]) for x in waveform})==16)
    for x in waveform:
        require(x["samples"]>0 and x["packets"]>0 and 0<=x["first"] and 0<x["active"])
        require(0<=x["clipped"]<=x["samples"] and 0<x["peak"]<=32768 and 0<=x["lead"]<x["duration"])
        require(abs(x["duration"]-x["samples"]/22.05)<1e-6)
    durations={}
    for x in waveform:
        k=f'{x["rate"]}/{x["pitch"]}/{int(x["separate"])}'
        durations.setdefault(k,[]).append(x["duration"])
    controls={k:stats(v) for k,v in durations.items()}
    classification=load("classified.json")
    require(sum(classification.values())==21)
    return [dict(deadline=evaluate(load("deadline.json")),deadline_sha=sha((ROOT/"deadline.json").read_bytes())),
            dict(voice=waveform,durations=controls),dict(previous_failures=classification),
            dict(continuous=analyze(load("continuous.json")),trace=sha((ROOT/"continuous.json").read_bytes()))]

if __name__=="__main__":
    if sys.argv[1:]==["--save"]:
        save(12,evidence(),["v2v/"+name+".py" for name in
             ("load_control","consent","continuous","validate_final","voice_validation","diagnose","cascade",
              "room","transport","app","audit_runs")]+["v2v/web/app.js"],
             "real voice controls, real paced shadow windows, classified historical failures")
    verify(12)
    doc=json.loads(Path("reports/phase-12/summary.json").read_bytes())
    require(doc["result"]["results"]==evidence())
