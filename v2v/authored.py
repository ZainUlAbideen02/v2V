"""Optional generated monologues. One uninterrupted synthesis request each.
No generated or recorded samples are written or sent over the network.
"""
import argparse
import threading
import numpy as np
from .profiles import Profiles
from .product import build
from .rehearse import pair,FILES
from .voice import RATE
from .trials import journal

PASSAGES={
    "en": "The garden is quiet. The trees are green and the flowers are growing in the warm sunshine. "
          "A gentle breeze is moving the leaves and the birds are singing in the branches above the path.",
    "es": "La mañana es tranquila. El sol ilumina las montañas y las flores crecen en el jardín. "
          "El aire fresco mueve las hojas de los árboles y los pájaros cantan cerca del río.",
    "vi": "Trời rất đẹp. Mặt trời đang chiếu sáng trên những ngọn đồi và những bông hoa trong vườn. "
          "Gió nhẹ thổi qua những hàng cây và chim hót trên cành bên dòng sông.",
}


def synthesize(stack,lang):
    raw=b"".join(chunk for chunk,_,_ in stack.voice.chunks(lang,PASSAGES[lang],threading.Event()))
    pcm=np.frombuffer(raw,"<i2").astype("f")/32768
    return np.interp(np.arange(0,len(pcm),RATE/16000),np.arange(len(pcm)),pcm).astype("f")


def run(profile):
    stack=Profiles(profile)
    try:
        obs={}
        fixtures={tag:synthesize(stack,tag) for tag in PASSAGES}
        http=build(stack,lambda row,key:obs.update({row["src"]:dict(row,key=key)}),fixtures=fixtures)
        thread=threading.Thread(target=http.serve_forever)
        thread.start()
        try:
            from itertools import combinations
            log=journal("authored",FILES+["v2v/authored.py"],profile=profile,stride=2,cost=stack.cost)
            for a,b in combinations(sorted(fixtures),2):
                pair(http,a,b,0,profile,False,obs,log)
        finally:
            http.shutdown()
            thread.join()
            http.server_close()
            http.rooms.close()
    finally:
        stack.close()

if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--profile",choices=["tiny","small"],default="small")
    run(parser.parse_args().profile)
