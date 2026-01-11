import json
import os
from src.data.database import DatabaseManager

JSONL_PATH = "data/training/gold_dataset_scientific.jsonl"

def migrate():
    if not os.path.exists(JSONL_PATH):
        print("No legacy JSONL file found.")
        return

    print(f"📦 Migrating {JSONL_PATH} to SQLite...")
    db = DatabaseManager()
    count = 0
    
    with open(JSONL_PATH, 'r') as f:
        for line in f:
            try:
                sample = json.loads(line)
                # Ensure it has an ID, if not generate one or use timestamp
                if "request_id" not in sample:
                     # Try to dig it out of output
                    try:
                        out = json.loads(sample.get("output", "{}"))
                        sample["request_id"] = out.get("request_id", str(count))
                    except:
                        sample["request_id"] = str(count)
                
                db.insert_sample(sample)
                count += 1
            except Exception as e:
                print(f"Skipping bad line: {e}")

    print(f"✅ Successfully migrated {count} samples to brain.db")
    
    # Rename old file to backup so we don't confuse it later
    os.rename(JSONL_PATH, JSONL_PATH + ".bak")
    print(f"Old file backed up to {JSONL_PATH}.bak")

if __name__ == "__main__":
    migrate()
