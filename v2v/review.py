"""Run historical verifiers against exact local checkpoint sources, without checkout changes."""
import subprocess,sys,shutil,tempfile
from pathlib import Path
from .live import DATA,dev

COMMITS={
    6:"d4e8762639844cf3ddee9e8bc1d61c8514c09b4e",
    7:"22a7e7c336a2b49ce406df8c0354133e32e6619d",
    8:"f6c035e27d5bd9ee1fb20a17a49820a9ef391964",
    9:"12c04b4e4b6db5fe2db8ff72b353bb793e33ddc8",
    10:"8052dc37d66272b00a1c41a103a914f7a2aa0d18",
    11:"44b2815de7940901ec1e4b61df2e8e4963340259",
}

def verify(n):
    commit=COMMITS[n]
    def git(*args):
        return subprocess.check_output(["git",*args])
    with tempfile.TemporaryDirectory(dir="private/overnight") as tmp:
        root=Path(tmp)
        for name in git("ls-tree","-r","--name-only",commit,"v2v","integrations").decode().splitlines():
            dest=root/name
            dest.parent.mkdir(parents=True,exist_ok=True)
            dest.write_bytes(git("show",commit+":"+name))
        for d in ("reports","private"):
            (root/d).symlink_to(Path(d).resolve(),target_is_directory=True)
        if n in (6,8):
            (root/DATA/"audio").mkdir(parents=True)
            shutil.copyfile(DATA/"manifest.jsonl",root/DATA/"manifest.jsonl")
            for r in dev("asr"):
                path=DATA/r["audio"]["path"]
                shutil.copyfile(path,root/path)
        def run(*args):
            subprocess.run([sys.executable,"-B","-m",*args],cwd=root,check=True)
        run("v2v.audit_runs",str(n))
        if n==8:
            run("v2v.comparison")
        if n==11 and Path("reports/phase-12/windows.json").is_file():
            run("v2v.windows")

if __name__=="__main__":
    for n in COMMITS:
        verify(n)
