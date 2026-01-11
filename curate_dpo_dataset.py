import json
import os
import random
from typing import List, Dict, Any

from src.data.database import DatabaseManager

# --- CONFIGURATION ---
OUTPUT_FILE = "data/training/dpo_train_dataset.json"
REJECTED_THRESHOLD = -0.3 # Easier to find losers
CHOSEN_THRESHOLD = 0.5

class DPOCurator:
    """
    Transforms raw labeled decisions into DPO contrastive pairs:
    (Context) -> {Chosen: Good Decision, Rejected: Bad Decision}
    """
    def __init__(self):
        self.db = DatabaseManager()
        self.raw_data = self._load_data()

    def _load_data(self) -> List[Dict[str, Any]]:
        # Fetch directly from DB
        # We fetch everything for now, but in production we'd filter tougher
        return self.db.get_training_data(limit=5000)

    def curate(self):
        print(f"🧐 Curating {len(self.raw_data)} samples for DPO...")
        
        # 1. Split into pools
        winners = [s for s in self.raw_data if s["outcome"].get("score", 0) >= CHOSEN_THRESHOLD]
        losers = [s for s in self.raw_data if s["outcome"].get("score", 0) <= REJECTED_THRESHOLD]
        
        print(f"📈 Winners: {len(winners)} | 📉 Losers: {len(losers)}")
        
        dpo_dataset = []

        # 2. Strategy 1: Real-World "What to avoid"
        # We take a loser (The LLM made a bad move) and contrast it with a 'Hypothetical Hold' 
        # or find if we have a winner in a similar regime.
        for loser in losers:
            # For every loser, the "better" action was almost certainly to HOLD (0 score).
            # We create a paired entry where the 'rejected' is the actual bad trade
            # and 'chosen' is a nullified version or a smarter alternative.
            
            dpo_dataset.append({
                "instruction": loser["instruction"],
                "input": loser["input"],
                "chosen": self._create_hold_response(loser),
                "rejected": loser["output"]
            })

        # 3. Strategy 2: "Mastery"
        # We take a winner and contrast it with a randomized 'bad' idea or a 'hold' 
        # to teach it that taking a good setup is better than being passive.
        for winner in winners:
            dpo_dataset.append({
                "instruction": winner["instruction"],
                "input": winner["input"],
                "chosen": winner["output"],
                "rejected": self._create_hold_response(winner)
            })

        # Shuffle and Save
        random.shuffle(dpo_dataset)
        with open(OUTPUT_FILE, 'w') as f:
            json.dump(dpo_dataset, f, indent=2)
            
        print(f"✅ DPO Dataset saved: {OUTPUT_FILE} ({len(dpo_dataset)} pairs)")

    def _create_hold_response(self, sample: Dict[str, Any]) -> str:
        # Reconstruct a valid JSON response from the LLM but with "hold"
        try:
            original = json.loads(sample["output"])
            hold_version = original.copy()
            hold_version["action"] = "hold"
            hold_version["rationale"] = "Market regime trend strength (ADX) or volatility does not meet the safety thresholds defined in the codex. Standing aside to preserve capital."
            hold_version["strategy_id_used"] = "none"
            return json.dumps(hold_version)
        except:
            return '{"action": "hold", "rationale": "Safety fallback."}'

if __name__ == "__main__":
    curator = DPOCurator()
    curator.curate()
