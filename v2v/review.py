"""Run historical verifiers against exact local checkpoint sources, without checkout changes."""
import subprocess,sys,shutil,tempfile
from pathlib import Path
from .live import DATA,dev

COMMITS={
    6:"1cb3476274840a86df3ea3795e77dc8deb720021",
    7:"68ffa4e09d8d6b43fab68ec1ee07ff9c2ed64eb5",
    8:"95f0637fe291a7aee2dc0e521f9cb716ac5ee9d9",
    9:"a1e2ffcb1022565f0dfed85dac00b094f6dee766",
    10:"c6c4d39646e34baee0e5b32ec58d822d5b64e6f5",
    11:"242ed51abf449292c2f6ccb8088be2da2c51ea75",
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
