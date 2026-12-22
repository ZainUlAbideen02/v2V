"""Only same-origin JSON POSTs with a custom header. No arbitrary file serving."""
import json
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from .room import Rooms

def server(stack,assets):
    rooms=Rooms(stack)
    class Handler(BaseHTTPRequestHandler):
        def log_message(self,*args):
            pass
        def setup(self):
            super().setup()
            self.connection.settimeout(4)
        def reply(self,code,body,mime="application/json"):
            self.send_response(code)
            self.send_header("Cache-Control","no-store")
            self.send_header("Content-Security-Policy","default-src 'self'; frame-ancestors 'none'; object-src 'none'")
            self.send_header("Content-Type",mime+"; charset=utf-8")
            self.send_header("Content-Length",str(len(body)))
            self.end_headers()
            self.wfile.write(body)
        def do_GET(self):
            if self.headers.get("Host")==host and self.path in assets:
                self.reply(200,*assets[self.path])
            else:
                self.reply(404,b"{}")
        def do_POST(self):
            if (self.headers.get("Host")!=host or self.path!="/control" or
                self.headers.get("Origin")!="http://"+host or self.headers.get("X-V2V")!="local"):
                return self.reply(403,b"{}")
            try:
                n=int(self.headers.get("Content-Length","0"))
                if not 0<n<=2048:
                    raise ValueError
                args=json.loads(self.rfile.read(n))
                if not isinstance(args,dict) or any(type(x) not in (str,bool) for x in args.values()):
                    raise ValueError
                if args=={"op":"info"}:
                    reg=stack.reg
                    result=dict(sources=rooms.sources,default=rooms.default,targets=sorted(reg.codes["mt"]),
                                voices=sorted(reg.codes["tts"].keys()-reg.unavailable.keys()))
                else:
                    result=rooms.command(**args)
            except (ValueError,TypeError,KeyError,RecursionError) as exc:
                message=str(exc) if type(exc)==ValueError and str(exc).startswith(
                    ("Voice","Room","Choose","Muted","Session","Unsupported","Join","Local","Unknown")) else "Invalid request"
                return self.reply(400,json.dumps(dict(error=message)).encode())
            self.reply(200,json.dumps(result).encode())
    http=ThreadingHTTPServer(("127.0.0.1",0),Handler)
    host="127.0.0.1:"+str(http.server_port)
    http.rooms=rooms
    return http
