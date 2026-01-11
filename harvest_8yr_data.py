import pandas as pd
import os
import json
import uuid
import random
from datetime import datetime
from typing import List, Dict, Any

from src.data.database import DatabaseManager
from src.engine.ai_enhanced_strategy import AIEnhancedStrategy
from src.llm.outcome_labeler import OutcomeLabeler
from src.config import Config

# --- CONFIGURATION ---
DATA_DIR = "data"
ASSETS = ["BTC_USDT_1h.csv", "ETH_USDT_1h.csv", "SOL_USDT_1h.csv"]
RESUME_STATE = "data/training/harvest_state.json"
MAX_CALLS_PER_SESSION = 200 # Higher limit for institutional scaling
TOTAL_GOAL = 10000

class GlobalHarvester:
    def __init__(self):
        print("🤖 Initializing Institutional Harvester (SQLite Edition)...")
        self.strategy = AIEnhancedStrategy()
        self.labeler = OutcomeLabeler(forward_window_h=24)
        self.db = DatabaseManager()
        
        if not os.path.exists("data/training"):
            os.makedirs("data/training")
            
        self.state = self._load_state()

    def _load_state(self):
        if os.path.exists(RESUME_STATE):
            with open(RESUME_STATE, 'r') as f:
                return json.load(f)
        return {
            "current_asset_idx": 0,
            "last_index": 200, 
            "total_samples": 0,
            "positive_count": 0,
            "positive_count": 0,
            "negative_count": 0,
            "regime_counts": {}
        }

    def _save_state(self, asset_idx, index):
        self.state["current_asset_idx"] = asset_idx
        self.state["last_index"] = index
        with open(RESUME_STATE, 'w') as f:
            json.dump(self.state, f)

    def run(self):
        asset_idx = self.state["current_asset_idx"]
        
        while asset_idx < len(ASSETS):
            asset_file = ASSETS[asset_idx]
            target_path = os.path.join(DATA_DIR, asset_file)
            
            print(f"📈 Loading Asset: {asset_file}")
            df = pd.read_csv(target_path)
            df['timestamp'] = pd.to_datetime(df['timestamp'], utc=True, format='mixed')
            df.set_index('timestamp', inplace=True)
            
            print(f"📊 Processing {asset_file} (8-year history)...")
            df = self.strategy.feature_engineer.add_indicators(df)
            
            start_idx = self.state["last_index"] if asset_idx == self.state["current_asset_idx"] else 200
            calls_made = 0
            
            for i in range(start_idx, len(df) - 48):
                if calls_made >= MAX_CALLS_PER_SESSION:
                    print(f"🛑 Session Limit ({MAX_CALLS_PER_SESSION}) reached. Stopping.")
                    self._save_state(asset_idx, i)
                    return

                window = df.iloc[max(0, i-200):i+1]
                current_ts = df.index[i].isoformat()
                
                # --- REGIME BALANCE CHECK ---
                regime_data = self.strategy.regime_manager.analyze_regime(window)
                current_regime = regime_data['regime_string']
                
                # Check dominance (if we have enough samples)
                if self.state["total_samples"] > 50:
                    count = self.state.get("regime_counts", {}).get(current_regime, 0)
                    share = count / self.state["total_samples"]
                    if share > 0.4: # Cap any single regime at 40%
                         # Skip 90% of the time to allow rare setups but reduce bulk
                         if random.random() < 0.9:
                             continue
                # ---------------------------
                
                # Intelligence Gating
                signal = self.strategy.generate_signal(window)
                
                # Check for setup activity
                is_potential = signal.get('action') != 'hold' or "Pre-filter" not in signal.get('reason', '')
                
                if is_potential:
                    # Expert Decision happened! Label it scientifically.
                    outcome = self.labeler.label_decision(signal, df, current_ts)
                    
                    if outcome:
                        score = outcome.get('score', 0)
                        self._save_sample(signal, outcome, current_ts, asset_file)
                        
                        calls_made += 1
                        self.state["total_samples"] += 1
                        if score > 0.3: self.state["positive_count"] += 1
                        if score < -0.3: self.state["negative_count"] += 1
                        
                        # Update Regime Count
                        if "regime_counts" not in self.state: self.state["regime_counts"] = {}
                        self.state["regime_counts"][current_regime] = self.state["regime_counts"].get(current_regime, 0) + 1
                        
                        print(f"✅ Sample {self.state['total_samples']} [{asset_file}]: Score={score}")
                
                if i % 1000 == 0:
                    self._save_state(asset_idx, i)
                    print(f"Progress: {i}/{len(df)} candles.")

            asset_idx += 1
            self.state["last_index"] = 200
            self._save_state(asset_idx, 200)

        print(f"🏁 Harvest complete. Total Samples: {self.state['total_samples']}")

    def _save_sample(self, decision, outcome, timestamp, asset):
        # Construct the instruction-style sample
        sample = {
            "timestamp": timestamp,
            "asset": asset,
            "instruction": "Analyze the provided market context and strategy codex. Select the most appropriate strategy and provide a detailed trading decision in JSON format.",
            "input": decision.get("prompt_sent_for_logging"), 
            "output": json.dumps(decision),
            "outcome": outcome,
            "request_id": decision.get("request_id") # Pass ID to DB
        }
        
        self.db.insert_sample(sample)

if __name__ == "__main__":
    harvester = GlobalHarvester()
    harvester.run()
