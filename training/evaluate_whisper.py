"""Evaluate a local Urdu Whisper checkpoint on unseen speakers."""
from __future__ import annotations

import argparse, json, math
from pathlib import Path
import numpy as np
import soundfile as sf
from scipy.signal import resample_poly
import torch
from jiwer import wer, cer
from transformers import WhisperForConditionalGeneration, WhisperProcessor

def main():
    ap=argparse.ArgumentParser(); ap.add_argument('--manifest',type=Path,default=Path('private/phase-20/urdu-manifest.jsonl')); ap.add_argument('--model',required=True); ap.add_argument('--limit',type=int,default=100); ap.add_argument('--output',type=Path,default=Path('private/phase-20/evaluation.json'))
    a=ap.parse_args(); rows=[json.loads(x) for x in a.manifest.open(encoding='utf-8') if '"split": "dev"' in x][:a.limit]
    proc=WhisperProcessor.from_pretrained(a.model,language='urdu',task='transcribe'); model=WhisperForConditionalGeneration.from_pretrained(a.model).eval(); device='mps' if torch.backends.mps.is_available() else 'cpu'; model.to(device)
    refs=[]; hyps=[]
    with torch.no_grad():
      for i,r in enumerate(rows,1):
        audio,rate=sf.read(r['audio'],dtype='float32'); audio=audio.mean(axis=1) if audio.ndim>1 else audio
        if rate!=16000:
          g=math.gcd(rate,16000); audio=resample_poly(audio,16000//g,rate//g).astype('float32')
        x=proc(audio,sampling_rate=16000,return_tensors='pt').input_features.to(device)
        y=model.generate(x,forced_decoder_ids=proc.get_decoder_prompt_ids(language='urdu',task='transcribe'),max_new_tokens=128)
        hyps.append(proc.batch_decode(y,skip_special_tokens=True)[0].strip()); refs.append(r['text'])
        if i%10==0: print(i,flush=True)
    result={'model':a.model,'records':len(rows),'speaker_count':len({r['speaker'] for r in rows}),'wer':wer(refs,hyps),'cer':cer(refs,hyps),'samples':list(zip(refs,hyps)),'device':device}
    a.output.parent.mkdir(parents=True,exist_ok=True); a.output.write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8'); print(json.dumps({k:result[k] for k in ('records','speaker_count','wer','cer','device')}))
if __name__=='__main__': main()
