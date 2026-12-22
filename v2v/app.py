"""Local prerecorded research client. Ctrl-C stops the server and model workers."""
from pathlib import Path
from .transport import server
from .cascade import Stack

def build(stack):
    root=Path(__file__).with_name("web")
    assets={url:((root/name).read_bytes(),mime) for url,name,mime in [
        ("/","index.html","text/html"),("/style.css","style.css","text/css"),
        ("/app.js","app.js","text/javascript")]}
    return server(stack,assets)

def main():
    print("Checking local models and development data…",flush=True)
    try:
        stack=Stack()
        http=build(stack)
    except Exception:
        raise SystemExit("Unavailable. Check .venv, v2v.assets check and v2v.evaluation verify.")
    try:
        print(f"http://127.0.0.1:{http.server_port}  •  Ctrl-C to stop",flush=True)
        http.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        http.server_close()
        http.rooms.close()
        stack.close()

if __name__=="__main__":
    main()
