"""Research interface. Reuse the historical silent client and its control plane."""
import json
from pathlib import Path
from .cascade import Stack
from .transport import server
from .media import attach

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

def build(stack):
    web=Path(__file__).with_name("web")
    assets={"/"+p:((web/p).read_bytes(),"text/"+mime) for p,mime in
        [("app.js","javascript"),("style.css","css"),("research.js","javascript"),("research.css","css")]}
    template=(web/"index.html").read_text()
    html=template.replace("</head>",'<link rel="stylesheet" href="/research.css"><script defer src="/research.js"></script></head>')
    assets["/"]=(html.encode(),"text/html")
    http=attach(server(stack,assets))
    assets["/inventory"]=(json.dumps(inventory(stack.reg,http.rooms.sources)).encode(),"application/json")
    return http

if __name__=="__main__":
    stack=Stack()
    try:
        http=build(stack)
        try:
            print(f"http://127.0.0.1:{http.server_port}  •  Ctrl-C to stop",flush=True)
            http.serve_forever()
        except KeyboardInterrupt:pass
        finally:
            http.server_close()
            http.rooms.close()
    finally:stack.close()
