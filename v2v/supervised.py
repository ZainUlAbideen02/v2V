"""Preflight for a future supervised build. No issuer or device adapter."""
from dataclasses import dataclass
from time import monotonic

STAGES={
    "capture":"Owner approval, two participant grants and reviewed device adapter required",
    "local transcript":"Requires capture clearance and a separate transcription grant",
    "translated captions":"Requires separate consent for each direction",
    "generic listening":"Requires listening clearance and independent playback consent",
    "live translation":"Requires timing, linguistic and device clearance for both participants",
}


@dataclass(frozen=True)
class Scope:
    room:str
    participant:str
    peer:str
    purpose:str
    source:str
    target:str
    generation:int
    peer_generation:int
    device:str


class Preflight:
    def __init__(self):
        self._expires={}

    def revoke(self,member):
        self._expires={s:t for s,t in self._expires.items()
                       if member not in (s.participant,s.peer)}

    def status(self,person,peers):
        now=monotonic()
        self._expires={s:t for s,t in self._expires.items() if t>now}
        checks=[]
        for purpose in STAGES:
            granted=0
            if len(peers)==1:
                other=peers[0]
                for a,b in ((person,other),(other,person)):
                    scope=Scope(a["room"],a["id"],b["id"],purpose,person["src"],other["dst"],
                                a["epoch"],b["epoch"],"unassigned")
                    granted+=scope in self._expires
            checks.append(dict(purpose=purpose,granted=granted,required=2,available=False))
        return checks
