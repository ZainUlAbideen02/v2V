"""Historical verification at immutable revisions plus current engineering checks."""
from pathlib import Path
import argparse,subprocess,sys,os,tempfile,shutil,json
from .audit_runs import require
from .trials import ROOT

BASE="6479f937026fbd7708e55790f177cbb40b204975"

# The immutable Phase 18 journals store pre-attribution commit IDs. Their
# verifier calls git show on these six snapshots when a source file differs.
JOURNAL_REVISIONS = {
    "e0fc50099f8913537864bf935e8ef2dad62bcec1": "13d1ebc6685b4c9ee0bd69d4d0b67da44627dcc1",
    "33be79923a9a84bfb6cfb4b4e8169b645ab5dd95": "e55195ed9174463ac4fe0761047366b4a572ce9e",
    "203c94bb48fdbdf41e6f070f19c8c595b36414c7": "4826fa460292d16591aef52d763478ebd1d503d3",
    "9494a1b1c7e98ec56e9f0248f631294c2bad6e63": "4de22fd4f072480da9ebb6e8e504f2741b88cc85",
    "ccffbf48364375db46f309fad35e99e2ae620ad0": "eeada2280650a0fec704c5a023c69883ddf5821f",
    "350abc428ff58662ce583dd4a0593d6398d2eb5d": "49c12e33d47616564cda209cad0811c4dd1303a3"
}


def journal_environment(root):
    """Give only the historical subprocess temporary Git aliases for identical trees."""
    objects = subprocess.check_output(
        ["git", "rev-parse", "--path-format=absolute", "--git-path", "objects"], text=True
    ).strip()
    git_dir = root.resolve() / "journal.git"
    subprocess.run(["git", "init", "-q", "--bare", str(git_dir)], check=True)
    env = dict(os.environ, GIT_DIR=str(git_dir), GIT_ALTERNATE_OBJECT_DIRECTORIES=objects)
    aliases = "".join(f"create refs/replace/{old} {new}\n" for old,new in JOURNAL_REVISIONS.items())
    subprocess.run(["git", "update-ref", "--stdin"], input=aliases, text=True, check=True, env=env)
    return env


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
        env = journal_environment(root) if revision != BASE else None
        subprocess.run([sys.executable,"-B","-m",*command],cwd=root,check=True,timeout=90,env=env)


def recorded_report():
    # Execute the unchanged report verifier against its measured sources and journals.
    historical("692138b1b6327fc1030e9d03d3eb5ac45b65a72d", ("v2v.conversation_report",))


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
