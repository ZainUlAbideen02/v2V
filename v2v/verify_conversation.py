"""Historical verification at immutable revisions plus current engineering checks."""
from pathlib import Path
import argparse,subprocess,sys,os,tempfile,shutil,json
from .audit_runs import require
from .trials import ROOT

BASE="42584a6f2cb031b34ce854baf9b04881e029cb61"

def historical(revision=BASE, command=("v2v.studies","17")):
    # Product and web files carry Phase 17 hashes. Never rewrite or relax them.
    ROOT.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=ROOT) as tmp:
        root=Path(tmp)
        for name in subprocess.check_output(["git","ls-tree","-r","--name-only",revision,
                                              "v2v","integrations"],text=True).splitlines():
            dest=root/name
            dest.parent.mkdir(parents=True,exist_ok=True)
            dest.write_bytes(subprocess.check_output(["git","show",revision+":"+name]))
        if revision != BASE:
            from .live import DATA, dev
            (root/DATA/"audio").mkdir(parents=True)
            shutil.copyfile(DATA/"manifest.jsonl",root/DATA/"manifest.jsonl")
            for item in dev("asr"):
                path=DATA/item["audio"]["path"]
                shutil.copyfile(path,root/path)
        for folder in ("reports","private"):
            (root/folder).symlink_to(Path(folder).resolve(),target_is_directory=True)
        subprocess.run([sys.executable,"-B","-m",*command],cwd=root,check=True,timeout=90)


def recorded_report():
    # Execute the unchanged report verifier against its measured sources and journals.
    historical("ffd9444223f339a1051fc8382539889b0409f294", ("v2v.conversation_report",))


def browser(test):
    env=os.environ.copy()
    modules=Path.home()/".cache/codex-runtimes/codex-primary-runtime/dependencies/node/node_modules"
    if (modules/"playwright").is_dir():
        env["NODE_PATH"]=str(modules)
        env["PATH"]=str(modules.parent/"bin")+os.pathsep+env["PATH"]
    if not shutil.which("node",path=env["PATH"]):
        raise RuntimeError("Local browser runner unavailable")
    if test!="conversation":
        subprocess.run([sys.executable,"integrations/local_browser.py",test],env=env,check=True,timeout=260)
        return
    import signal,socket,time,selectors
    app=subprocess.Popen([sys.executable,"-u","-m","v2v.product","--replay"],stdout=subprocess.PIPE,text=True)
    try:
        with selectors.DefaultSelector() as selector:
            selector.register(app.stdout,selectors.EVENT_READ)
            require(selector.select(60))
            url=app.stdout.readline().split()[0]
        require(url.startswith("http://127.0.0.1:"))
        ROOT.mkdir(parents=True,exist_ok=True)
        path=ROOT/f"browser-{time.time_ns()}.log"
        with path.open("x") as log:
            subprocess.run(["node","integrations/conversation.cjs",url],env=env,stdout=log,
                           timeout=220,check=True)
        print(path.name,path.read_text())
    finally:
        app.send_signal(signal.SIGINT)
        try:app.wait(timeout=30)
        except subprocess.TimeoutExpired:
            app.terminate()
            app.wait(timeout=10)
            raise
    with socket.socket() as s:
        require(app.returncode==0 and s.connect_ex(("127.0.0.1",int(url.split(":")[-1])))!=0)

def verify():
    for cmd in ("pip check","v2v.evaluation verify","v2v.evaluation audit","v2v.assets check",
                "v2v.upgrade check","pytest -q",
                "pytest -q integrations/asr_real.py integrations/mt_real.py integrations/tts_real.py integrations/cascade_real.py",
                "v2v.lab all verify","v2v.review","v2v.validate_final","v2v.studies 13 14 15 16",
                "v2v.check_matched"):
        subprocess.run([sys.executable,"-m",*cmd.split()],check=True,timeout=240)
    historical()
    recorded_report()
    for test in ("media","release","conversation"):browser(test)
    subprocess.run([sys.executable,"-m","v2v.rehearse","--scope","short"],check=True,timeout=200)
    print("Engineering checks passed. Human, delivery and performance gates are separate.")

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--only",choices=["media","release","conversation","historical","report"])
    mode=p.parse_args().only
    if mode=="historical":historical()
    elif mode=="report":
        recorded_report()
    elif mode:browser(mode)
    else:verify()
