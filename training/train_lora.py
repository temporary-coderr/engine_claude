#!/usr/bin/env python3
"""QLoRA fine-tuning for the WISE-LAB scene director.

Dataset: JSONL, one {"messages":[system,user,assistant]} conversation per line.
Requires a CUDA GPU. The base model is frozen; only PEFT adapter weights are saved.
"""
import argparse
import json
import os
from pathlib import Path

import torch
from datasets import Dataset
from peft import LoraConfig, get_peft_model, prepare_model_for_kbit_training
from transformers import (
    AutoModelForCausalLM,
    AutoTokenizer,
    BitsAndBytesConfig,
    Trainer,
    TrainingArguments,
)


def read_examples(path):
    rows = []
    with open(path, encoding="utf-8") as handle:
        for line_no, line in enumerate(handle, 1):
            if not line.strip():
                continue
            item = json.loads(line)
            messages = item.get("messages")
            if not isinstance(messages, list):
                raise ValueError(f"line {line_no}: expected a messages array")
            roles = [m.get("role") for m in messages]
            if roles != ["system", "user", "assistant"]:
                raise ValueError(f"line {line_no}: roles must be system, user, assistant in that order")
            if not all(isinstance(m.get("content"), str) and m["content"].strip() for m in messages):
                raise ValueError(f"line {line_no}: every message needs non-empty string content")
            rows.append({"messages": messages})
    if len(rows) < 8:
        raise ValueError(f"Need at least 8 curated examples; found {len(rows)}. Aim for 100+ varied approved scenes.")
    return rows


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--data", default="training/data/director_train.jsonl")
    parser.add_argument("--output", default="artifacts/wiselab-director-lora")
    parser.add_argument("--base-model", default=os.getenv("WISELAB_LORA_BASE_MODEL", "Qwen/Qwen2.5-3B-Instruct"))
    parser.add_argument("--epochs", type=float, default=3)
    parser.add_argument("--max-length", type=int, default=8192)
    parser.add_argument("--rank", type=int, default=16)
    args = parser.parse_args()

    if not torch.cuda.is_available():
        raise SystemExit("CUDA GPU required. Run this on a CUDA-enabled Linux runner or GPU workstation.")
    if not torch.cuda.is_bf16_supported():
        fp16 = True
    else:
        fp16 = False

    rows = read_examples(args.data)
    tokenizer = AutoTokenizer.from_pretrained(args.base_model, use_fast=True)
    if tokenizer.pad_token is None:
        tokenizer.pad_token = tokenizer.eos_token

    def tokenize(example):
        messages = example["messages"]
        prompt = tokenizer.apply_chat_template(
            messages[:-1], tokenize=False, add_generation_prompt=True
        )
        full_text = tokenizer.apply_chat_template(
            messages, tokenize=False, add_generation_prompt=False
        )
        prompt_ids = tokenizer(prompt, add_special_tokens=False)["input_ids"]
        encoded = tokenizer(full_text, add_special_tokens=False, truncation=True, max_length=args.max_length)
        prefix_len = min(len(prompt_ids), len(encoded["input_ids"]))
        labels = [-100] * prefix_len + encoded["input_ids"][prefix_len:]
        if not any(token != -100 for token in labels):
            raise ValueError("An example has no assistant tokens after truncation; increase --max-length or shorten it.")
        encoded["labels"] = labels
        return encoded

    tokenized = Dataset.from_list(rows).map(
        tokenize, remove_columns=["messages"]
    )

    def collate(features):
        labels = [feature["labels"] for feature in features]
        model_features = [{"input_ids": f["input_ids"], "attention_mask": f["attention_mask"]}
                          for f in features]
        batch = tokenizer.pad(model_features, padding=True, return_tensors="pt")
        max_len = batch["input_ids"].shape[1]
        padded_labels = torch.full((len(labels), max_len), -100, dtype=torch.long)
        for index, values in enumerate(labels):
            padded_labels[index, :len(values)] = torch.tensor(values, dtype=torch.long)
        batch["labels"] = padded_labels
        return batch
    quant = BitsAndBytesConfig(
        load_in_4bit=True,
        bnb_4bit_quant_type="nf4",
        bnb_4bit_compute_dtype=torch.float16 if fp16 else torch.bfloat16,
        bnb_4bit_use_double_quant=True,
    )
    model = AutoModelForCausalLM.from_pretrained(
        args.base_model, quantization_config=quant, device_map="auto"
    )
    model.config.use_cache = False
    model = prepare_model_for_kbit_training(model)
    config = LoraConfig(
        r=args.rank,
        lora_alpha=args.rank * 2,
        lora_dropout=0.05,
        bias="none",
        task_type="CAUSAL_LM",
        target_modules="all-linear",
    )
    model = get_peft_model(model, config)
    model.print_trainable_parameters()

    training_args = TrainingArguments(
        output_dir=args.output,
        num_train_epochs=args.epochs,
        per_device_train_batch_size=1,
        gradient_accumulation_steps=8,
        learning_rate=2e-4,
        warmup_ratio=0.05,
        lr_scheduler_type="cosine",
        logging_steps=5,
        save_strategy="epoch",
        save_total_limit=2,
        fp16=fp16,
        bf16=not fp16,
        gradient_checkpointing=True,
        optim="paged_adamw_8bit",
        report_to="none",
        remove_unused_columns=False,
    )
    trainer = Trainer(
        model=model,
        args=training_args,
        train_dataset=tokenized,
        data_collator=collate,
    )
    trainer.train()
    Path(args.output).mkdir(parents=True, exist_ok=True)
    trainer.model.save_pretrained(args.output)
    tokenizer.save_pretrained(args.output)
    with open(Path(args.output) / "wiselab_training_meta.json", "w", encoding="utf-8") as f:
        json.dump({
            "base_model": args.base_model,
            "examples": len(rows),
            "epochs": args.epochs,
            "rank": args.rank,
            "max_length": args.max_length,
            "purpose": "WISE-LAB cinematic scene-plan generation",
        }, f, indent=2)
    print(f"Saved WISE-LAB LoRA adapter to {args.output}")


if __name__ == "__main__":
    main()
