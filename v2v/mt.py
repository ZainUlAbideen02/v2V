"""Many-to-many CPU retranslation and conservative irreversible span policies."""
from collections import Counter
import unicodedata
import regex

from .assets import provision
from .languages import registry
from .live import Session, common, units


def chrf(pairs: list[tuple[str,str]]) -> float:
    """Corpus chrF2, orders 1..6, effective order, case sensitive, no whitespace."""
    precision, recall = [], []
    for n in range(1,7):
        hit = total = gold = 0
        for hyp, ref in pairs:
            def grams(text):
                x = "".join(text.split())
                return Counter(x[i:i+n] for i in range(len(x)-n+1))
            x, y = grams(hyp), grams(ref)
            hit += sum((x & y).values())
            total += sum(x.values())
            gold += sum(y.values())
        if total and gold:
            precision.append(hit/total)
            recall.append(hit/gold)
    if not precision or not sum(precision):
        return 0.
    p, r = sum(precision)/len(precision), sum(recall)/len(recall)
    return round(500*p*r/(4*p+r),6)


class Translator:
    def __init__(self):
        import ctranslate2 as ct
        import sentencepiece as sp
        path = provision("mt")
        self.routes = registry()
        self.sp = sp.SentencePieceProcessor(model_file=str(path/"sentencepiece.bpe.model"))
        self.model = ct.Translator(str(path),device="cpu",compute_type="int8",
                                   inter_threads=1,intra_threads=4)

    def __call__(self, text: str, src: str, dst: str, pivot=None) -> str:
        route = self.routes.route(src,dst,pivot)
        if not route["mt"]["available"] or not text.strip() or len(text)>4096:
            raise ValueError("missing direction or invalid input")
        codes = route["mt"]["codes"]
        for a,b in zip(codes,codes[1:]):
            tokens = [f"__{a}__"] + self.sp.encode(text,out_type=str) + ["</s>"]
            if len(tokens)>512 or any(regex.fullmatch("__[a-z]{2,3}__",t) for t in tokens[1:]):
                raise ValueError("input budget or tag violation")
            prefix = f"__{b}__"
            result = self.model.translate_batch([tokens],target_prefix=[[prefix]], beam_size=1,
                        max_input_length=512,max_decoding_length=256)[0].hypotheses[0]
            if not result or result[0]!=prefix or len(result)>=255:
                raise ValueError("invalid or capped generation")
            text = self.sp.decode(result[1:]).strip()
            if not text or regex.search("__[a-z]{2,3}__",text):
                raise ValueError("invalid result")
        return text

    def close(self):
        self.model.unload_model()


# Original cues only. Unsupported linguistic context is deferred.
CUES = {
    "en": "not no don't never cannot maybe perhaps instead sorry left right stop open close turn before after",
    "vi": "không chưa chẳng đừng trái phải nhầm mở đóng xin",
    "ur": "نہیں نہ مت شاید معاف دائیں بائیں کھولو بند",
}


def risky(text: str, lang: str) -> bool:
    if lang not in CUES:
        return True
    words = regex.findall(r"[\p{L}\p{M}']+", text)
    return (bool(regex.search(r"[\p{N}%$€£?؟:/]|[\p{Han}\p{Hiragana}]",text))
            or (lang=="ur" and bool(regex.search(r"\p{Latin}",text)))
            or (lang!="ur" and bool(regex.search(r"\p{Arabic}",text)))
            or any(w.casefold() in CUES[lang].split() for w in words)
            or any(w[0].isupper() for w in words[1:]))


class Policy(Session):
    """Consume one translation result at a time. No reference or future input."""
    def __init__(self, stream: str, src: str, dst: str, mode: str, rate=1000):
        if mode not in ("wait","agreement"):
            raise ValueError("bad mode")
        self.src = src
        super().__init__(stream,dst,mode,rate)

    def start(self):
        super().start()
        self.count = self.last_arrival = self.erased = 0
        self.last_source = ""
        self.conflicted = False

    def push(self, source: str, target: str, end: int, covered: int,
             final=False, complete=True) -> list[dict]:
        if (self.done or end<self.end or len(source)>4096 or len(target)>4096
                or not 0<=covered<=len(units(source))):
            raise ValueError("invalid revision")
        self.count += 1
        agreed = common(self.previous,target)
        revised = bool(self.previous) and not target.startswith(self.previous)
        if revised:
            self.erased += len(units(self.previous))-len(units(agreed))
            self.revision += 1
        conflict = not target.startswith(self.fixed)
        self.conflicted |= conflict
        events = [self.emit("revise" if revised else "tentative",end,text=target,
                            stable=len(units(self.fixed)), reason="replacement" if revised else "prefix")]
        reason = "insufficient_context"
        candidate = ""
        if self.conflicted:
            reason = "committed_conflict"
        elif not target.strip() or not source.strip() or not complete:
            reason = "incomplete"
        elif final:
            candidate, reason = target, "authorized_final"
        elif risky(source,self.src) or risky(target,self.lang):
            reason = "critical_or_unassessed"
        elif covered >= 12:
            # Only whole, agreed clauses are eligible. Wait-k keeps 4 source
            # graphemes unreleased. Agreement instead needs a stable source break.
            boundary = list(regex.finditer(r"[.!。۔](?:\s|$)", agreed))
            src_prefix = "".join(units(source)[:covered])
            breaks = list(regex.finditer(r"[.!。۔](?:\s|$)",src_prefix))
            if breaks and boundary:
                budget = len(units(src_prefix[breaks[0].end():]))
                if self.config=="agreement" or budget>=4:
                    candidate = agreed[:boundary[0].end()].rstrip()
                    reason = "clause_agreement" if self.config=="agreement" else "wait_k4"
        if candidate.startswith(self.fixed) and candidate[len(self.fixed):].strip():
            delta = candidate[len(self.fixed):]
            self.fixed = candidate
            events.append(self.emit("commit",end,text=delta,span=f"{self.stream}/{self.generation}/{self.seq+1}",
                                    stable=len(units(candidate)),reason=reason))
        else:
            if 1000*(end-self.last_arrival)/self.rate>=3000:
                reason = "budget_defer/"+reason
            events.append(self.emit("wait",end,reason=reason))
        if events[-1]["kind"]=="commit":
            self.last_arrival = end
        self.previous, self.last_source = target, source
        if final:
            events.extend(self.flush())
        for event in events:
            event["covered"] = covered
        return events

