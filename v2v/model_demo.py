"""Optional stronger local recognition with explicit rollback. Silent only."""
import argparse
from .cascade import Stack,clips,signal,routes,compact
from .upgrade import Small
from .quality import Retry

def select(stack,profile):
    if profile=="small":
        stack.asr.close()
        stack.asr=Small()
    if profile=="retry":
        stack.mt.model=Retry(stack.mt.model.model)
    return stack

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--profile",choices=["tiny","small","retry"],default="tiny")
    p.add_argument("--source")
    p.add_argument("--target")
    args=p.parse_args()
    s=Stack()
    try:
        select(s,args.profile)
        row=next(r for r in clips() if args.source in (None,r["language"]))
        src=row["language"]
        dst=args.target or next(b for a,b in routes(s.reg) if a==src)
        print(args.profile,src,dst,compact(s.run(signal(row),src,[dst],stride=2)))
    finally:
        s.close()
