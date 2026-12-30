"""Speaker-disjoint Urdu Whisper fine-tuning.

The manifest and checkpoints are private/local.  This intentionally trains only
on the train speaker partition and evaluates on unseen dev speakers.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
import soundfile as sf
import torch
from scipy.signal import resample_poly
from datasets import Dataset
from transformers import (
    Seq2SeqTrainer,
    Seq2SeqTrainingArguments,
    WhisperForConditionalGeneration,
    WhisperProcessor,
)


def load_manifest(path: Path) -> Dataset:
    rows = [json.loads(line) for line in path.open(encoding="utf-8")]
    return Dataset.from_list(rows)


class Collator:
    def __init__(self, processor: WhisperProcessor):
        self.processor = processor

    def __call__(self, features):
        inputs, labels = [], []
        for f in features:
            audio, rate = sf.read(f["audio"], dtype="float32")
            if audio.ndim > 1:
                audio = audio.mean(axis=1)
            if rate != 16000:
                from math import gcd
                g = gcd(rate, 16000)
                audio = resample_poly(audio, 16000 // g, rate // g).astype("float32")
                rate = 16000
            inputs.append(self.processor.feature_extractor(audio, sampling_rate=rate).input_features[0])
            labels.append(self.processor.tokenizer(f["text"], max_length=448, truncation=True).input_ids)
        batch = {"input_features": torch.tensor(np.asarray(inputs), dtype=torch.float32)}
        padded = self.processor.tokenizer.pad({"input_ids": labels}, return_tensors="pt")
        batch["labels"] = padded.input_ids.masked_fill(padded.attention_mask.ne(1), -100)
        batch.pop("input_ids", None)
        return batch


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--manifest", type=Path, default=Path("private/phase-20/urdu-manifest.jsonl"))
    ap.add_argument("--model", default="openai/whisper-large-v3-turbo")
    ap.add_argument("--output", type=Path, default=Path("private/phase-20/whisper-urdu-finetuned"))
    ap.add_argument("--max-steps", type=int, default=-1)
    ap.add_argument("--epochs", type=float, default=1.0)
    args = ap.parse_args()
    ds = load_manifest(args.manifest)
    train = ds.filter(lambda x: x["split"] == "train")
    dev = ds.filter(lambda x: x["split"] == "dev")
    processor = WhisperProcessor.from_pretrained(args.model, language="urdu", task="transcribe")
    model = WhisperForConditionalGeneration.from_pretrained(args.model)
    model.config.forced_decoder_ids = processor.get_decoder_prompt_ids(language="urdu", task="transcribe")
    model.config.suppress_tokens = []
    print(f"trainable params: {sum(p.numel() for p in model.parameters() if p.requires_grad)} || all params: {sum(p.numel() for p in model.parameters())}")
    device = "mps" if torch.backends.mps.is_available() else "cpu"
    model.to(device)
    args.output.mkdir(parents=True, exist_ok=True)
    train_args = Seq2SeqTrainingArguments(
        output_dir=str(args.output), per_device_train_batch_size=1, per_device_eval_batch_size=1,
        gradient_accumulation_steps=8, learning_rate=1e-4, warmup_steps=50,
        num_train_epochs=args.epochs, max_steps=args.max_steps,
        eval_strategy="steps", eval_steps=250, save_steps=250, logging_steps=10,
        predict_with_generate=False, fp16=False, report_to=[], remove_unused_columns=False,
        dataloader_num_workers=0, use_cpu=(device == "cpu"),
    )
    trainer = Seq2SeqTrainer(model=model, args=train_args, train_dataset=train, eval_dataset=dev, data_collator=Collator(processor), tokenizer=processor)
    result = trainer.train()
    trainer.save_model(str(args.output))
    processor.save_pretrained(str(args.output))
    (args.output / "training_summary.json").write_text(json.dumps({"model": args.model, "method": "full-finetune", "train_records": len(train), "dev_records": len(dev), "train_result": result.metrics, "device": device}, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
