"""A private, causal timing experiment. No policy here grants delivery.

Offsets count original graphemes. Normalized strings exist only in the risk detector.
The lexical hints are incomplete and independent of backend availability.
"""
from dataclasses import dataclass
import unicodedata
import regex
from .live import common, units
from .mt import CUES


@dataclass(frozen=True)
class Hints:
    script: str
    terms: frozenset
    compact: bool = False


def resources():
    # Extend the existing language resources by exact tag, never by direction.
    extra = {
        "en": ("Latin", "wait correction wrong actually except cancel minus plus without "
               "kg km gram grams kilogram kilograms kilo kilos pounds miles meters metres "
               "one two three four five six seven eight nine ten hundred thousand "
               "fifteen fifty first second tomorrow yesterday if unless"),
        "vi": ("Latin", "khoan chờ sai sửa thay hủy chưa đừng khoan ký kg mét một hai ba năm mười"),
        "ur": ("Arabic", "رکو غلط بلکہ لیکن بغیر شاید نہیں کلو میٹر ایک دو تین پانچ دس"),
        "es": ("Latin", "no nunca tampoco sin nada espera perdón corrección equivocado izquierda derecha "
               "antes después salvo metros kilos gramos dos tres cuatro cinco diez quince cincuenta"),
        "fr": ("Latin", "ne non pas jamais rien sans pardon attends erreur plutôt gauche droite après avant kilos mètres deux trois"),
        "ja": ("Han Hiragana Katakana", "ない ません だめ 待 訂正 いや ず 年 月 日 円 キロ"),
    }
    return {tag:Hints(script,frozenset((CUES.get(tag,"")+" "+terms).split()),tag=="ja")
            for tag,(script,terms) in extra.items()}


def risk(raw,hints):
    s=unicodedata.normalize("NFKC",raw)
    s=regex.sub(r"\p{Cf}","",s)
    if regex.search(r"[\p{N}\p{Sc}%％?？؟:/]|\ufffd",s):
        return "critical"
    if not hints:
        return "unassessed"
    allowed="".join(r"\p{"+name+"}" for name in hints.script.split())
    if regex.search("[^"+allowed+r"\p{M}\p{P}\p{Z}\s]",s):
        return "unassessed"
    lower=s.casefold()
    words=regex.findall(r"[\p{L}\p{M}]+",lower)
    if not words:
        return "unassessed"
    if hints.compact:
        return "critical" if any(t in lower for t in hints.terms) else None
    # Token punctuation, contractions, split negation and unfinished corrective onsets.
    if (not hints.terms.isdisjoint(words) or
        regex.search(r"n\s*['’ʼ]\s*t\b|\bn[\s.\-]+o\b|\b(?:n|no|don|isn|can|nah|khô|نہ)\W*$",lower)):
        return "critical"
    for m in regex.finditer(r"[\p{L}\p{M}]+",s):
        w=m.group()
        if w[0].isupper() and (w.isupper() and len(w)>1 or
                not regex.search(r"(?:^|[.!?。۔])\s*$",s[:m.start()])):
            return "unassessed"
    return None


def boundary(old,new,hints):
    """Require corroboration of the complete earlier span, never cut a changed word."""
    if not old or not new.startswith(old):
        return False
    if not hints.compact and len(new)>len(old) and regex.match(r"[\p{L}\p{M}]",new[len(old)]):
        return False
    return bool(regex.search(r"[.!。！？۔,،;；]$",old) or
                len(regex.findall(r"[\p{L}\p{M}]+",old))>=3 or
                hints.compact and len(units(old))>=5)


def confirmed(old,new):
    # Model punctuation after a prefix is often provisional. Keep only original
    # graphemes and never discard a lexical change to manufacture agreement.
    stable=common(old,new)
    if regex.fullmatch(r"[\p{P}\s]*",old[len(stable):]):
        return stable.rstrip()
    return ""


class Decision:
    def __init__(self,src,dst,registry=None,hints=None):
        self.src,self.dst=src,dst
        self.supported=True
        if registry is not None:
            route=registry.route(src,dst)
            self.supported=route["asr"]["available"] and route["mt"]["available"]
        self.hints=hints if hints is not None else resources()
        self.fixed=self.anchor=self.x=self.y=""
        self.conflict=self.done=False
        self.seq=0
        self.last=-1
        self.spans=[]

    def clause(self,x,stable):
        """An intact source clause confirmed by a growing, later ASR revision.

        Translate just this unit, once, independently of a volatile full-caption
        translation. This is evidence about source stability, not target fidelity.
        """
        a=self.hints.get(self.src)
        if (self.done or self.fixed or self.conflict or not self.supported or
                not a or self.dst not in self.hints or risk(x,a) or not x.startswith(stable)):
            return ""
        shared=common(self.x,stable)
        match=regex.match(r"^.+?[.!。۔](?=\s|$|[\p{Han}\p{Hiragana}])",shared)
        if not match or len(units(x))<=len(units(self.x)):
            return ""
        part=match.group()
        if not boundary(part,x,a) or not regex.search(r"\p{L}",x[len(part):]):
            return ""
        length=len(units(part)) if a.compact else len(regex.findall(r"[\p{L}\p{M}]+",part))
        return part if length>=3 else ""

    def push(self,x,y,covered,ms,end=False,debt=0,*,pause=False,revision=False,clause=""):
        if ms<self.last or not 0<=covered<=len(units(x)):
            raise ValueError("invalid decision clock or coverage")
        self.last=ms
        self.seq+=1
        start=len(units(self.anchor))
        target_start=len(units(self.fixed))
        a,b=self.hints.get(self.src),self.hints.get(self.dst)
        risks=(risk(x,a),risk(y,b)) if x and y else ()
        sx,sy=confirmed(self.x,x),confirmed(self.y,y)
        # A later lexical revision need not invalidate an entire previously
        # corroborated sentence on both tracks. Require paired boundaries.
        if not (sx and sy):
            left=regex.match(r"^.*?[.!。۔](?=\s|$|[\p{Han}\p{Hiragana}])",common(self.x,x)[len(self.anchor):])
            right=regex.match(r"^.*?[.!。۔](?=\s|$|[\p{Han}\p{Hiragana}])",common(self.y,y)[len(self.fixed):])
            if left and right:
                sx=self.anchor+left.group()
                sy=self.fixed+right.group()
        delta=""
        reason="context"
        if self.done:
            reason="closed"
        elif not self.supported:
            reason="unsupported"
        elif (self.conflict or not x.startswith(self.anchor) or not y.startswith(self.fixed)
              or self.fixed and (covered<start or "critical" in risks)):
            reason="conflict"
            self.conflict=True
        elif not a or not b:
            reason="unassessed"
        elif risks and any(risks):
            reason="critical" if "critical" in risks else "unassessed"
        elif revision:
            reason="retracted"
        elif debt>1500:
            reason="backlog"
        elif clause:
            if (not end and y.strip() and clause==self.clause(x,"".join(units(x)[:covered]))
                    and regex.search(r"\p{L}",y) and not risk(y,b)):
                self.anchor,self.fixed=clause,y
                delta=y
                reason="stable_clause"
                self.spans.append((0,len(units(clause)),0,len(units(y))))
        elif (x and y and covered>=len(units(sx))>start and sy.startswith(self.fixed) and
              boundary(sx,x,a) and boundary(sy,y,b) and
              ((x!=self.x and y!=self.y) or pause)):
            part=sy[len(self.fixed):]
            if part.strip() and regex.search(r"\p{L}",part) and sx[len(self.anchor):].strip():
                delta=part
                self.anchor,self.fixed=sx,sy
                reason="pause" if pause else "agreement"
                self.spans.append((start,len(units(self.anchor)),target_start,len(units(self.fixed))))
        revised=revision or not (x.startswith(self.x) and y.startswith(self.y))
        if not self.done:
            self.x,self.y=x,y
            self.done=end
        return dict(action="FINISH" if self.done else "COMMIT" if delta else "REVISE" if revised else "WAIT",
                    seq=self.seq,reason=reason,delta=delta,conflict=self.conflict,delivery=False,
                    source_start=start,source_end=len(units(self.anchor)),target_start=target_start,
                    target_end=len(units(self.fixed)),suffix=x[len(self.anchor):] if x.startswith(self.anchor) else x)
