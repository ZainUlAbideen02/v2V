"""Run as python -m integrations.mic_browser. Only generated input and muted Chrome."""
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
from threading import Thread, Event
import wave

from v2v.microphone import build
from v2v.profiles import Profiles


def main():
    env = os.environ.copy()
    modules = Path.home()/".cache/codex-runtimes/codex-primary-runtime/dependencies/node/node_modules"
    if (modules/"playwright").is_dir():
        env["NODE_PATH"] = str(modules)
        env["PATH"] = str(modules.parent/"bin") + os.pathsep + env["PATH"]
    stack = Profiles("small")
    try:
        with TemporaryDirectory() as folder:
            fixture = Path(folder)/"phrases.wav"
            with wave.open(str(fixture),"wb") as out:
                rate = stack.voice.rate
                out.setparams((1,2,rate,0,"NONE",""))
                out.writeframes(bytes(2*rate))
                for text in ("Hello, how are you today?", "The weather is beautiful this morning."):
                    for pcm, _, _ in stack.voice.chunks("en",text,Event()):
                        out.writeframes(pcm)
                    out.writeframes(bytes(16*rate))
            http = build(stack)
            worker = Thread(target=http.serve_forever)
            worker.start()
            try:
                subprocess.run(["node","integrations/mic_browser.cjs",
                                f"http://127.0.0.1:{http.server_port}",str(fixture)],
                               env=env,check=True,timeout=70)
            finally:
                http.shutdown()
                worker.join()
                http.server_close()
    finally:
        stack.close()


if __name__=="__main__":
    main()
