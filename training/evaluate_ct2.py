"""Evaluate a converted local CTranslate2 Whisper checkpoint on Urdu."""
from __future__ import annotations
import argparse, json
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import numpy as np
import soundfile as sf
from scipy.signal import resample_poly
import math
import ctranslate2
from jiwer import wer, cer
from transformers import WhisperProcessor
from v2v.whisper import features

def main():
    ap=argparse.ArgumentParser(); ap.add_argument('--manifest',type=Path,default=Path('private/phase-20/urdu-manifest.jsonl')); ap.add_argument('--model',type=Path,required=True); ap.add_argument('--limit',type=int,default=100); ap.add_argument('--device',default='mps'); ap.add_argument('--output',type=Path,default=Path('private/phase-20/evaluation-ct2.json')); a=ap.parse_args()
    rows=[json.loads(x) for x in a.manifest.open(encoding='utf-8') if '"split": "dev"' in x][:a.limit]
    proc=WhisperProcessor.from_pretrained('private/phase-20/whisper-urdu-finetuned'); tok=proc.tokenizer
    model=ctranslate2.models.Whisper(str(a.model),device=a.device,compute_type='float16' if a.device=='mps' else 'int8_float32',intra_threads=4,inter_threads=1)
    prompt=[tok.convert_tokens_to_ids(x) for x in ('<|startoftranscript|>','<|ur|>','<|transcribe|>','<|notimestamps|>')]
    refs=[]; hyps=[]
    for i,r in enumerate(rows,1):
        audio,rate=sf.read(r['audio'],dtype='float32'); audio=audio.mean(axis=1) if audio.ndim>1 else audio
        if rate!=16000:
            g=math.gcd(rate,16000); audio=resample_poly(audio,16000//g,rate//g).astype('float32'); rate=16000
        result=model.generate(ctranslate2.StorageView.from_array(features(audio)),[prompt],beam_size=1,max_length=448)[0]
        hyps.append(tok.decode(result.sequences_ids[0],skip_special_tokens=True).strip()); refs.append(r['text'])
        if i%10==0: print(i,flush=True)
    out={'model':str(a.model),'records':len(rows),'speaker_count':len({r['speaker'] for r in rows}),'wer':wer(refs,hyps),'cer':cer(refs,hyps),'device':a.device,'samples':list(zip(refs,hyps))}; a.output.parent.mkdir(parents=True,exist_ok=True); a.output.write_text(json.dumps(out,ensure_ascii=False,indent=2),encoding='utf-8'); print(json.dumps({k:out[k] for k in ('records','speaker_count','wer','cer','device')}))
if __name__=='__main__': main()
