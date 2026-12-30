"""Local microphone translation by default. Explicit --replay for the old research harness."""
import argparse
import json
from pathlib import Path
from .cascade import Stack
from .transport import server
from .media import attach
from .conversation_rooms import install,STAGES
from .profiles import Profiles
from .intent import resources


def inventory(reg,sources):
    data=json.loads(Path("reports/phase-13/summary.json").read_bytes())["result"]
    return dict(replay=sources,stages={
        k:dict(installed=reg.installed[k],declared=sorted(mapping),
               local=sorted(t for t in mapping if reg.installed[k] and
                            (k!="tts" or t not in reg.unavailable)))
        for k,mapping in reg.codes.items()},
        measured=dict(asr=sorted(k.split("/")[-1] for k in data if k.startswith("asr/tiny4/") and not k.endswith("/all")),
                      mt=sorted(k.split("/")[-1] for k in data if k.startswith("mt/clean/") and not k.endswith("/all")),
                      tts=sorted(set(v["lang"] for v in data["controlled_voice"]))),
        reviewed=[],delivery=False)


def build(stack,observe=None,*,fixtures=None):
    web=Path(__file__).with_name("web")
    assets={"/"+p:((web/p).read_bytes(),"text/"+mime) for p,mime in
        [("app.js","javascript"),("style.css","css"),("research.js","javascript"),("research.css","css")]}
    template=(web/"index.html").read_text()
    extra='<link rel="stylesheet" href="/research.css"><script defer src="/research.js"></script>'
    http=attach(server(stack,assets))
    info=inventory(stack.reg,http.rooms.sources)
    if isinstance(stack,Profiles):
        counts=install(http.rooms,observe,fixtures)
        info.update(profiles=list(stack.models),timingHints=sorted(resources()),defaultProfile=stack.default,counts=counts,supervised=STAGES)
        assets["/conversation.js"]=((web/"conversation.js").read_bytes(),"text/javascript")
        extra+='<script defer src="/conversation.js"></script>'
        template=template.replace("Whisper Tiny","Selected Whisper profile").replace(
            "final-only experimental rendering","experimental buffers in an isolated silent receiver")
    assets["/"]=(template.replace("</head>",extra+"</head>").encode(),"text/html")
    assets["/inventory"]=(json.dumps(info).encode(),"application/json")
    return http


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--profile",choices=["tiny","small"])
    parser.add_argument("--replay", action="store_true", help="Run the prerecorded research client")
    parser.add_argument("--port", type=int, default=0)
    parser.add_argument("--mac-voice", help="Exact target bindings, e.g. en=en-GB,es=es-ES (default eSpeak NG)")
    parser.add_argument("--neural-voice", help="Opt-in bindings, e.g. ur=matcha,en=en-US/Eleanor")
    parser.add_argument("--turbo-for", help="Comma-separated exact forward ASR targets, e.g. ur,en")
    parser.add_argument("--madlad-for", help="Exact direct microphone directions, e.g. en:ur,ur:en")
    parser.add_argument("--urdu-model", help="Optional local CTranslate2 Urdu checkpoint directory")
    parser.add_argument("--quality-pipeline", action="store_true",
                        help="Enable candidate normalization and conservative safety selection")
    args=parser.parse_args()
    if args.madlad_for is not None and args.replay:
        parser.error("MADLAD is available in microphone mode only.")
    if args.turbo_for is not None and (args.replay or args.profile == "tiny"):
        parser.error("Turbo is a microphone-only comparison with Small.")
    if (args.mac_voice is not None or args.neural_voice is not None) and args.replay:
        parser.error("Voice bindings are only available in microphone mode.")
    if not 0 <= args.port <= 65535 or (args.replay and args.port):
        parser.error("Use a valid local port in microphone mode only.")
    try:
        stack=Profiles(args.profile or ("tiny" if args.replay else "small"))
    except (ValueError,RuntimeError,OSError):
        raise SystemExit("Selected model unavailable. Verify local assets or explicitly choose --profile tiny.")
    try:
        if args.replay:
            http=build(stack)
        else:
            from .microphone import build as mic_server
            if args.urdu_model is not None:
                from .urdu_model import UrduFineTuned
                try:
                    stack.urdu_model = UrduFineTuned(args.urdu_model)
                except (ValueError, OSError, RuntimeError, ImportError):
                    parser.error("Check the local Urdu checkpoint directory or omit --urdu-model.")
            if args.mac_voice is not None or args.neural_voice is not None:
                import subprocess
                from .native import Native
                try:
                    if args.neural_voice is not None:
                        from .neural import Voices
                        stack.native = Voices(args.neural_voice, args.mac_voice)
                    else:
                        stack.native = Native(args.mac_voice)
                except (ValueError, OSError, RuntimeError, EOFError, subprocess.SubprocessError):
                    parser.error("Check installed voice assets and exact bindings or omit voice options for eSpeak NG.")
            if args.turbo_for is not None:
                from .turbo import Turbo
                stack.turbo_for = set(args.turbo_for.split(","))
                stack.turbo = Turbo()
                codes = stack.reg.codes["asr"]
                if any(codes.get(k) not in stack.turbo.codes for k in stack.turbo_for):
                    parser.error("Unsupported Turbo input language.")
            if args.madlad_for is not None:
                from .madlad import Madlad
                try:
                    stack.madlad = Madlad(stack.reg, args.madlad_for)
                except (ValueError, RuntimeError, OSError, ImportError):
                    parser.error("Check local MADLAD assets and exact source:target directions.")
            if args.quality_pipeline:
                from .quality_pipeline import QualityPipeline
                stack.quality_pipeline = QualityPipeline()
            http=mic_server(stack,args.port)
        try:
            print(f"http://127.0.0.1:{http.server_port}  •  Ctrl-C to stop",flush=True)
            http.serve_forever()
        except KeyboardInterrupt:pass
        finally:
            http.server_close()
            if args.replay: http.rooms.close()
    finally:
        if hasattr(stack, "madlad"):
            stack.madlad.close()
        if hasattr(stack, "turbo"):
            stack.turbo.close()
        if hasattr(stack, "native"):
            stack.native.close()
        if hasattr(stack, "urdu_model"):
            stack.urdu_model.close()
        stack.close()

if __name__=="__main__":main()
