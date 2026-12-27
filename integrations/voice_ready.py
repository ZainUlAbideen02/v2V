"""Serial paired browser timings on synthetic PCM with shared ASR and MT."""
import base64
from contextlib import closing
from copy import copy
import json
import os
from pathlib import Path
import subprocess
from threading import Thread

from integrations.meaning_study import ROUTES, pcm, synth
from v2v.microphone import build
from v2v.native import Native
from v2v.profiles import Profiles


def main():
    env = os.environ.copy()
    modules = Path.home()/".cache/codex-runtimes/codex-primary-runtime/dependencies/node/node_modules"
    if (modules/"playwright").is_dir():
        env["NODE_PATH"] = str(modules)
        env["PATH"] = str(modules.parent/"bin") + os.pathsep + env["PATH"]
    with closing(Profiles("small")) as stack, closing(Native("es=es-ES,fr=fr-FR,de=de-DE,en=en-GB")) as voice:
        other = copy(stack)
        other.native = voice
        fixtures = [(a, b, base64.b64encode(pcm(synth(stack, a, text))).decode())
                    for a, b, text in ROUTES if b in voice.labels]
        servers = [build(stack), build(other)]
        threads = [Thread(target=s.serve_forever) for s in servers]
        for t in threads:
            t.start()
        try:
            subprocess.run(["node", "integrations/voice_ready.cjs", *(str(s.server_port) for s in servers)],
                           input=json.dumps(fixtures), text=True, env=env, timeout=150, check=True)
        finally:
            for s, t in zip(servers, threads):
                s.shutdown()
                t.join()
                s.server_close()


if __name__ == "__main__":
    main()
