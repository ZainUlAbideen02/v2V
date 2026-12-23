"""Opt-in loopback test transport. Only two exact synthetic waveforms can enter."""
import base64,json,time,struct
from .room import token

def tone(period):
    return base64.b64encode(struct.pack("<960h",*(4096 if i%period<period//2 else -4096
                                                  for i in range(960)))).decode()
TONES={p:tone(p) for p in (80,48)}

class Track:
    def __init__(self):
        self.frames={}
        self.cursor=self.lost=self.overrun=0
    def push(self,seq,pcm):
        if type(seq)!=int or not self.cursor<=seq<min(3000,self.cursor+32) or seq in self.frames:
            raise ValueError
        if len(self.frames)>=12:
            self.overrun+=1
            raise BufferError
        self.frames[seq]=pcm
    def pull(self,flush):
        if self.frames and (flush or max(self.frames)>=self.cursor+2):
            while self.cursor not in self.frames:
                self.cursor+=1
                self.lost+=1
            self.cursor+=1
            return dict(seq=self.cursor-1,pcm=self.frames.pop(self.cursor-1),lost=self.lost)
        return dict(lost=self.lost)

class Media:
    def __init__(self,rooms):
        self.rooms=rooms
        self.grants={}
        self.tracks={}
        original=rooms.invalidate
        def invalidate(key):
            self.revoke(key)
            original(key)
        rooms.invalidate=invalidate

    def revoke(self,key):
        self.grants.pop(key,None)
        for pair in list(self.tracks):
            if key in pair:del self.tracks[pair]

    def command(self,key,op,grant="",peer="",channel="",seq=None,pcm="",flush=False):
        with self.rooms.lock:
            self.rooms.expire()
            now=time.monotonic()
            for k,g in list(self.grants.items()):
                if g["until"]<=now:self.revoke(k)
            m=self.rooms.members[key]
            if op=="revoke":
                self.revoke(key)
                return {}
            if m["solo"] or m["muted"] or type(flush)!=bool:raise ValueError
            if op=="generated":
                self.revoke(key)
                self.grants[key]=dict(id=token(),channel=token(),epoch=m["epoch"],room=m["room"],until=now+60)
                return dict(grant=self.grants[key]["id"],generation=m["epoch"],rate=48000,channels=1)
            g=self.grants[key]
            if g["id"]!=grant or g["epoch"]!=m["epoch"] or g["room"]!=m["room"]:raise ValueError
            other=next((k for k,p in self.rooms.members.items() if k!=key and p["id"]==peer
                        and p["room"]==m["room"] and k in self.grants and not p["muted"]),None)
            if other is not None and op=="subscribe":return dict(channel=self.grants[other]["channel"])
            if other is None or self.grants[other]["channel"]!=channel or op not in ("send","receive"):raise ValueError
            pair=(key,other) if op=="send" else (other,key)
            period=80 if m["id"]<peer else 48
            if op=="send":
                if pcm!=TONES[period]:raise ValueError
                if seq==0 and pair not in self.tracks:
                    if len(self.tracks)>=128:raise ValueError
                    self.tracks[pair]=Track()
                self.tracks[pair].push(seq,pcm)
                return dict(sent=seq)
            return self.tracks[pair].pull(flush)

def attach(http):
    media=Media(http.rooms)
    host="127.0.0.1:"+str(http.server_port)
    class Handler(http.RequestHandlerClass):
        def end_headers(self):
            self.send_header("Permissions-Policy","microphone=(), camera=(), autoplay=()")
            super().end_headers()
        def do_POST(self):
            if self.path!="/media":return super().do_POST()
            if (self.headers.get("Host")!=host or self.headers.get("Origin")!="http://"+host
                    or self.headers.get("X-V2V")!="local"):return self.reply(403,b"{}")
            try:
                n=int(self.headers.get("Content-Length","0"))
                if not 0<n<=4096:raise ValueError
                result=media.command(**json.loads(self.rfile.read(n)))
            except (ValueError,KeyError,TypeError,BufferError,RecursionError):
                return self.reply(400,b"{}")
            self.reply(200,json.dumps(result).encode())
    http.RequestHandlerClass=Handler
    return http

if __name__=="__main__":
    from .app import build,Stack
    stack=Stack()
    try:
        http=attach(build(stack))
        print(f"http://127.0.0.1:{http.server_port}",flush=True)
        try:http.serve_forever()
        except KeyboardInterrupt:pass
        finally:
            http.server_close()
            http.rooms.close()
    finally:stack.close()
