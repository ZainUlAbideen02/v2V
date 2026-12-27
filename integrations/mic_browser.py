"""Run as python -m integrations.mic_browser. Only generated input and muted Chrome."""
import argparse
import os
from pathlib import Path
import subprocess
from threading import Thread, Event

from v2v.microphone import build
from v2v.profiles import Profiles


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--native", action="store_true")
    args = parser.parse_args()
    env = os.environ.copy()
    modules = Path.home()/".cache/codex-runtimes/codex-primary-runtime/dependencies/node/node_modules"
    if (modules/"playwright").is_dir():
        env["NODE_PATH"] = str(modules)
        env["PATH"] = str(modules.parent/"bin") + os.pathsep + env["PATH"]
    stack = Profiles("small")
    try:
        rate = stack.voice.rate
        fixture = bytearray(2*rate)
        for text in ("Hello, how are you today?", "The weather is beautiful this morning."):
            for pcm, _, _ in stack.voice.chunks("en",text,Event()):
                fixture.extend(pcm)
            fixture.extend(bytes(2*rate))
        if args.native:
            from v2v.native import Native
            stack.native = Native("es=es-ES")
        http = build(stack)
        worker = Thread(target=http.serve_forever)
        worker.start()
        try:
            subprocess.run(["node","integrations/mic_browser.cjs",
                            f"http://127.0.0.1:{http.server_port}",str(rate), "native" if args.native else "baseline"],
                           input=fixture,env=env,check=True,timeout=90)
        finally:
            http.shutdown()
            worker.join()
            http.server_close()
    finally:
        if args.native and hasattr(stack, "native"):
            stack.native.close()
        stack.close()


if __name__=="__main__":
    main()
