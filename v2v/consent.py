"""Non-operational preservation boundary for fictitious authorization tests."""
from dataclasses import dataclass,field
from typing import Callable
from time import monotonic

@dataclass
class Consent:
    clock:Callable=monotonic
    scope:tuple|None=None
    expires:float=0.
    pending:set=field(default_factory=set)
    generation:int=0

    def grant(self,person:str,room:str,ttl:float):
        self.withdraw()
        if not person or not room or not 0<ttl<=600:
            raise ValueError("invalid simulated scope")
        self.scope=(person,room)
        self.expires=self.clock()+ttl

    def withdraw(self):
        self.pending.clear()
        self.scope=None
        self.expires=0.
        self.generation+=1

    def check(self,person,room):
        if self.scope and self.clock()>=self.expires:
            self.withdraw()
        return self.scope==(person,room)

    def profile(self,lang,inventory):
        # No identity analysis, synthesis adapter or biometric storage exists.
        if lang not in inventory:
            raise ValueError("no generic profile")
        return inventory[lang]

    def preserve(self,*args):
        raise PermissionError("identity transfer disabled")
