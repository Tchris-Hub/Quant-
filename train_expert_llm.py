"""
Expert Trading LLM - Fine-Tuning Script (Unsloth Edition)
---------------------------------------------------------
This script performs LoRA fine-tuning on the Phi-3.5 (or Llama 3) model
using the curated DPO/SFT dataset.

Note: Requires Unsloth, PyTorch, and a GPU with 8GB+ VRAM.
"""

from unsloth import FastLanguageModel
import torch
from trl import SFTTrainer
from transformers import TrainingArguments
from datasets import load_dataset
import os

# --- SETTINGS ---
MODEL_NAME = "unsloth/Phi-3.5-mini-instruct" # Fast, local-friendly
DATASET_PATH = "data/training/dpo_train_dataset.json" # Created by curate_dpo_dataset.py
OUTPUT_DIR = "models/expert_trader_lora"
MAX_SEQ_LENGTH = 2048 # Fit market context + strategy codex

def train():
    # 1. Load Model and Tokenizer
    print("🚀 Loading Base Model with Unsloth...")
    model, tokenizer = FastLanguageModel.from_pretrained(
        model_name = MODEL_NAME,
        max_seq_length = MAX_SEQ_LENGTH,
        load_in_4bit = True, # Save VRAM
    )

    # 2. Add LoRA Adapters
    model = FastLanguageModel.get_peft_model(
        model,
        r = 16, # Rank
        target_modules = ["q_proj", "k_proj", "v_proj", "o_proj",
                         "gate_proj", "up_proj", "down_proj",],
        lora_alpha = 16,
        lora_dropout = 0, # Optimized for speed
        bias = "none",
    )

    # 3. Load Curated Dataset
    print(f"📊 Loading Dataset: {DATASET_PATH}")
    dataset = load_dataset("json", data_files=DATASET_PATH, split="train")

    # 4. Define Trainer
    trainer = SFTTrainer(
        model = model,
        train_dataset = dataset,
        dataset_text_field = "chosen", # For SFT, we train on the 'Chosen' path
        max_seq_length = MAX_SEQ_LENGTH,
        tokenizer = tokenizer,
        args = TrainingArguments(
            per_device_train_batch_size = 2,
            gradient_accumulation_steps = 4,
            warmup_steps = 5,
            max_steps = 60, # Small dataset = fast training
            learning_rate = 2e-4,
            fp16 = not torch.cuda.is_bf16_supported(),
            bf16 = torch.cuda.is_bf16_supported(),
            logging_steps = 1,
            output_dir = OUTPUT_DIR,
        ),
    )

    # 5. Execute Training
    print("🔥 Starting Fine-Tuning...")
    trainer.train()

    # 6. Save LoRA Adapter
    print(f"💾 Saving Expert Adapter to {OUTPUT_DIR}")
    model.save_pretrained(OUTPUT_DIR)
    tokenizer.save_pretrained(OUTPUT_DIR)

    # 7. (Optional) Export to GGUF for Ollama
    # Note: Requires 'llama.cpp' installed
    # model.save_pretrained_gguf("models/expert_trader_v1", tokenizer, quantization_method = "q4_k_m")

if __name__ == "__main__":
    if not os.path.exists(DATASET_PATH):
        print(f"❌ Error: Dataset not found. Please run curate_dpo_dataset.py first.")
    else:
        train()
