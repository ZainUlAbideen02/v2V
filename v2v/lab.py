"""One offline command surface. Text and audio remain private by default."""
import argparse
import json
import os
from pathlib import Path

from .live import dev, inside, signal
from .evidence import report, summarize
from .measure import read


def demo_asr(args):
    from .asr import Recognition, capture
    from .whisper import Whisper
    from .recognition import run_clip
    import wave
    import numpy as np
    backend = Whisper()
    try:
        lang = args.source
        if args.mic or args.wav:
            if not lang:
                raise ValueError("select source")
            if args.mic:
                stream, rate = capture(5), 48000
            else:
                with wave.open(str(inside(Path("private"),args.wav)),"rb") as f:
                    rate = f.getframerate()
                    if f.getsampwidth()!=2 or f.getnchannels()!=1 or f.getnframes()>rate*120:
                        raise ValueError("mono PCM16 required")
                    x = np.frombuffer(f.readframes(f.getnframes()),"<i2").astype("f")/32768
                stream = ((x[i:i+rate//50],i) for i in range(0,len(x),rate//50))
            r = Recognition(backend,"demo",lang,2,rate)
            n = 0
            for chunk, offset in stream:
                n += len(r.push(chunk,offset))
            n += len(r.flush())
            r.close()
            return {"events":n}
        item = next(i for i in dev("asr") if lang in (None,"auto",i["language"]))
        result = run_clip(backend,signal(item),lang or item["language"],"stride2","demo")
        return {"events":len(result["events"]),"nonempty":bool(result["output"])}
    finally:
        backend.close()


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument("stage",choices=["asr","mt","tts","all"])
    parser.add_argument("action",choices=["demo","quick","full","summary","verify","publish-report"])
    parser.add_argument("--run")
    parser.add_argument("--source")
    parser.add_argument("--target")
    parser.add_argument("--pivot")
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--mic",action="store_true")
    group.add_argument("--wav")
    group.add_argument("--play",action="store_true")
    args = parser.parse_args(argv)
    try:
        if (args.mic or args.wav) and (args.stage,args.action)!=("asr","demo"):
            raise ValueError("ASR only")
        if args.play and (args.stage,args.action)!=("tts","demo"):
            raise ValueError("TTS only")
        for stage in (["asr","mt","tts"] if args.stage=="all" else [args.stage]):
            if args.action=="verify":
                report(stage)
            elif args.action=="publish-report":
                if not args.run or args.stage=="all":
                    raise ValueError("one run required")
                report(stage,args.run)
            elif args.action=="summary":
                print(json.dumps(summarize(read(stage,args.run))))
            else:
                if stage=="asr":
                    from .recognition import run
                    demo = demo_asr
                elif stage=="mt":
                    from .translation import run, demo
                else:
                    from .synthesis import run, demo
                if args.action=="demo":
                    print(json.dumps(demo(args)))
                else:
                    run(quick=args.action=="quick")
        return 0
    except (Exception,KeyboardInterrupt) as exc:
        print(json.dumps(dict(stage=args.stage,status="failure",reason=type(exc).__name__,
                              hint="check local artifacts, route, dev data and trace revision")))
        return 1


if __name__ == "__main__":
    os.environ.setdefault("HF_HUB_OFFLINE","1")
    os.environ.setdefault("TRANSFORMERS_OFFLINE","1")
    raise SystemExit(main())
