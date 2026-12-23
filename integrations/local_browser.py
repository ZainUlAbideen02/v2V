"""Run an allowlisted loopback integration with local Node + Playwright."""
import argparse,subprocess,signal,socket,sys,selectors
from pathlib import Path
import time

def exercise(test):
    module="v2v.media" if test=="media" else "v2v.product"
    app=subprocess.Popen([sys.executable,"-u","-m",module,*(["--replay"] if module=="v2v.product" else [])],stdout=subprocess.PIPE,text=True)
    try:
        selector=selectors.DefaultSelector()
        selector.register(app.stdout,selectors.EVENT_READ)
        for _ in range(4):
            if not selector.select(60):raise TimeoutError
            line=app.stdout.readline()
            if line.startswith("http://127.0.0.1:"):
                url=line.split()[0]
                break
        else:raise RuntimeError("launch failed")
        path=Path("private/phase-13-17")/f"{test}-{time.time_ns()}.log"
        path.parent.mkdir(parents=True,exist_ok=True)
        with path.open("x") as output:
            subprocess.run(["node",f"integrations/{test}.cjs",url],check=True,timeout=180,stdout=output)
    finally:
        app.send_signal(signal.SIGINT)
        try:app.wait(timeout=30)
        except subprocess.TimeoutExpired:
            app.terminate()
            app.wait(timeout=10)
            raise
    with socket.socket() as s:
        if app.returncode or s.connect_ex(("127.0.0.1",int(url.split(":")[-1])))==0:
            raise RuntimeError("shutdown failed")
    print(path.name,path.read_text(),"closed")

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("test",choices=["media","release"])
    exercise(p.parse_args().test)
