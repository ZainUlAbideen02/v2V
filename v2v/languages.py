"""Strict tag routing with separate declared, local and observed evidence."""
import argparse
import json
import re
from pathlib import Path

from .assets import provision


def tag(value: str) -> str:
    if not re.fullmatch("[a-zA-Z]{2,3}(?:-[A-Za-z0-9]{1,8})*", value):
        raise ValueError("invalid language tag")
    return "-".join(s.lower() if i == 0 else s.title() if len(s)==4 else
                    s.upper() if len(s)==2 else s.lower() for i,s in enumerate(value.split("-")))


def voice_inventory() -> tuple[dict, dict]:
    try:
        import espeakng_loader
        directory = Path(espeakng_loader.get_data_path())/"lang"
    except (ImportError, RuntimeError):
        return {}, {}
    missing = {}
    found = {}
    for p in sorted(directory.rglob("*")):
        if not p.is_file():
            continue
        lines = p.read_text(errors="ignore").splitlines()
        codes = [s.split()[1] for s in lines
                 if s.startswith("language ")]
        for code in codes:
            if code != codes[0] and code.lower() != p.name.lower():
                continue
            try:
                key = tag(code)
                found[key] = p.relative_to(directory).as_posix()
                dictionary = next((s.split()[1] for s in lines if s.startswith("dictionary ")),
                                  key.split("-")[0])
                if not (directory.parent/(dictionary+"_dict")).is_file():
                    missing[key] = "missing local dictionary"
            except ValueError:
                continue
    return found, missing


def voices() -> dict:
    declared, missing = voice_inventory()
    return {k:v for k,v in declared.items() if k not in missing}


class Registry:
    def __init__(self, inputs: dict, text: dict, outputs: dict, edges=None,
                 installed=(True,True,True), exercised=None, unavailable=None):
        self.codes = {"asr": inputs, "mt": text, "tts": outputs}
        self.installed = dict(zip(self.codes, installed))
        self.unavailable = unavailable or {}
        self.edges = edges
        self.exercised = exercised or {}

    def leg(self, src: str, dst: str) -> bool:
        return (self.installed["mt"] and src in self.codes["mt"] and dst in self.codes["mt"]
                and (self.edges is None or (src,dst) in self.edges))

    def supports_phrase(self, src, dst):
        """Microphone routes allow direct translation or transcription only."""
        return (self.installed["asr"] and src in self.codes["asr"]
                and (src == dst or self.leg(src, dst)))

    def route(self, source: str, target: str, pivot=None) -> dict:
        a,b = tag(source),tag(target)
        via = tag(pivot) if pivot else None
        if via and (via in (a,b) or a == b):
            raise ValueError("circular route")
        path = [a] if a == b else [a,via,b] if via else [a,b]
        meta = dict(path=path, bypass=a==b, changes=[])
        for stage, keys in (("asr",[a]), ("mt",path if a!=b else []), ("tts",[b])):
            mapping = self.codes[stage]
            missing = [k for k in keys if k not in mapping]
            ok = not keys or (self.installed[stage] and not missing)
            if stage == "mt":
                ok = ok and all(self.leg(x,y) for x,y in zip(path,path[1:]))
            reason = (None if ok else "unsupported exact tag" if missing else
                      "asset unavailable" if not self.installed[stage] else "missing direction")
            if stage=="tts" and b in self.unavailable:
                ok,reason = False,self.unavailable[b]
            meta[stage] = dict(backend={"asr":"Whisper","mt":"M2M100","tts":"eSpeak NG"}[stage],
                               codes=[mapping.get(k) for k in keys], available=ok, reason=reason,
                               exercised=bool(keys) and all(k in self.exercised.get(stage, [])
                                   for k in ([x+"-"+y for x,y in zip(path,path[1:])]
                                             if stage=="mt" else keys)))
        meta["available"] = all(meta[k]["available"] for k in self.codes)
        return meta


def registry() -> Registry:
    spec = json.loads(Path(__file__).with_name("codes.json").read_bytes())
    mappings, installed = [], []
    for stage in ("asr", "mt"):
        codes = spec[stage]
        try:
            import ctranslate2
            folder = provision(stage)
            if stage == "asr":
                vocab = (folder/"vocabulary.txt").read_text().split("\n")
                codes = [vocab[i][2:-2] for i in json.loads((folder/"config.json").read_bytes())["lang_ids"]]
            else:
                import sentencepiece
                vocab = set(json.loads((folder/"shared_vocabulary.json").read_bytes()))
                codes = [c for c in codes if f"__{c}__" in vocab]
            installed.append(True)
        except (ImportError, ValueError, OSError):
            installed.append(False)
        # Backend token names differ from public language subtags.
        aliases = {"jw": "jv"} if stage == "asr" else {"ns": "nso"}
        mappings.append({aliases.get(c, c): c for c in codes})
    out, missing = voice_inventory()
    if out:
        try:
            from .voice import assets
            assets()
        except (ValueError,ImportError,RuntimeError,OSError):
            missing = dict.fromkeys(out,"unverified voice assets")
    observed = {}
    for n, stage in enumerate(("asr","mt","tts"), 3):
        path = Path(f"reports/phase-{n}/summary.json")
        if path.is_file():
            observed[stage] = json.loads(path.read_bytes())["exercised"]
    return Registry(*mappings, out, installed=[*installed,bool(out.keys()-missing.keys())], exercised=observed, unavailable=missing)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=["list","describe","route"])
    parser.add_argument("tags", nargs="*")
    parser.add_argument("--pivot")
    a = parser.parse_args()
    try:
        r = registry()
        if a.action == "list":
            result = dict(declared_codes=r.codes, installed=r.installed, exercised=r.exercised, unavailable_voices=r.unavailable)
        elif a.action == "describe":
            name, = a.tags
            result = r.route(name,name)
            result["mt_code"] = r.codes["mt"].get(tag(name))
            if not any(tag(name) in m for m in r.codes.values()):
                raise ValueError("unknown tag")
        else:
            src, dst = a.tags
            result = r.route(src,dst,a.pivot)
        print(json.dumps(result, ensure_ascii=False))
        return int(a.action=="route" and not result["available"])
    except ValueError:
        print('{"error":"invalid, unknown or circular language request"}')
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
