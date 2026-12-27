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
    args=parser.parse_args()
    if args.mac_voice is not None and args.replay:
        parser.error("macOS voices are only available in microphone mode.")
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
            if args.mac_voice is not None:
                import subprocess
                from .native import Native
                try:
                    stack.native = Native(args.mac_voice)
                except (ValueError, OSError, RuntimeError, subprocess.SubprocessError):
                    parser.error("Check installed compact voices and target=locale bindings or omit --mac-voice for eSpeak NG.")
            http=mic_server(stack,args.port)
        try:
            print(f"http://127.0.0.1:{http.server_port}  •  Ctrl-C to stop",flush=True)
            http.serve_forever()
        except KeyboardInterrupt:pass
        finally:
            http.server_close()
            if args.replay: http.rooms.close()
    finally:
        if hasattr(stack, "native"):
            stack.native.close()
        stack.close()

if __name__=="__main__":main()
