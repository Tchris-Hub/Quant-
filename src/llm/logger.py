import json
import os
from datetime import datetime
from typing import Dict, Any

class DecisionLogger:
    """
    Logs EVERY market context, prompt, and LLM decision to builds a dataset for fine-tuning.
    Saves to JSONL format.
    """
    def __init__(self, log_dir: str = "logs/llm"):
        self.log_dir = log_dir
        if not os.path.exists(self.log_dir):
            os.makedirs(self.log_dir)
        
        self.log_file = os.path.join(self.log_dir, f"decisions_{datetime.now().strftime('%Y%m%d')}.jsonl")

    def log_decision(self, market_context: Dict[str, Any], prompt: str, raw_response: str, parsed_decision: Dict[str, Any], validation_error: str = None):
        """
        Logs a single decision event.
        """
        entry = {
            "timestamp": datetime.utcnow().isoformat(),
            "market_state": {
                "price": market_context.get("price"),
                "regime": market_context.get("market_regime"),
                "indicators": market_context.get("indicators")
            },
            "prompt": prompt,
            "raw_llm_output": raw_response,
            "parsed_decision": parsed_decision,
            "validation_error": validation_error,
            "outcome_label": {
                "pnl_1h": None, # To be filled by backtest/live tracker
                "pnl_4h": None,
                "is_success": None
            }
        }

        with open(self.log_file, "a") as f:
            f.write(json.dumps(entry) + "\n")

    def update_outcome(self, request_id: str, pnl: float, success_flag: bool):
        """
        [Stub] For later use: scan log and update the outcome fields for a specific request.
        """
        pass
