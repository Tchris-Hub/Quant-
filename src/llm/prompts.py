import json
import uuid
from datetime import datetime
from enum import Enum
from typing import List, Optional, Dict, Any, Union
from pydantic import BaseModel, Field, ValidationError

# --- 1. Output Schemas ---
# Production-ready schema for trading decisions

class TradeAction(str, Enum):
    BUY = "BUY"
    SELL = "SELL"
    HOLD = "HOLD"

class TradeSide(str, Enum):
    LONG = "LONG"
    SHORT = "SHORT"
    NONE = "NONE"

class TradeDecision(BaseModel):
    request_id: str = Field(..., description="Unique ID for this decision request.")
    timestamp: str = Field(..., description="ISO timestamp of the decision.")
    action: TradeAction = Field(..., description="BUY, SELL, or HOLD.")
    side: TradeSide = Field(TradeSide.NONE, description="Direction: LONG or SHORT. Use NONE for HOLD.")
    confidence: float = Field(..., ge=0.0, le=1.0, description="Confidence (0.0 to 1.0). High confidence requires 3+ matching triggers.")
    quantity_pct: float = Field(..., ge=0.0, le=1.0, description="Percentage of available capital to use (0.0 to 1.0).")
    notional: Optional[float] = Field(None, description="Suggested USD notional value for the trade.")
    leverage: int = Field(1, ge=1, description="Target leverage (default 1).")
    price: Optional[float] = Field(None, description="Target entry price (Market if null).")
    stop_loss_price: Optional[float] = Field(None, description="Absolute price level for stop loss.")
    take_profit_price: Optional[float] = Field(None, description="Absolute price level for take profit.")
    rationale: str = Field(..., description="Concise explanation citing indicators and strategy logic.")
    strategy_id_used: str = Field(..., description="ID of the selected strategy from the Codex.")
    trigger_match: Optional[str] = Field(None, description="The specific trigger condition that matched (e.g., 'RSI < 30').")

# --- 2. Prompt Templates ---

SYSTEM_PROMPT = """You are a Senior Quantitative Trader. 
Your goal is to maximize risk-adjusted returns by strictly following the provided trading strategies.

CORE RULES:
1. STRATEGY GATING: Only choose a strategy if its conditions are met. Otherwise, output HOLD.
2. DETERMINISTIC OUTPUT: You MUST output strictly valid JSON matching the schema provided.
3. RISK MANAGEMENT: Prioritize capital preservation. Set realistic Stop Loss and Take Profit levels.
4. CONFIDENCE: Define confidence based on alignment: 0.8+ requires multiple indicators (e.g., Trend + RSI + Volume) confirming.
"""

USER_PROMPT_TEMPLATE = """
### CONTEXT
Request ID: {request_id}
Timestamp: {timestamp}
Market Price: {price}
Market Regime: {regime_string}

### METRICS
{metrics_json}

### STRATEGY CODEX
{strategies_json}

### INSTRUCTIONS
1. Analyze the Metrics against the Strategy Codex.
2. Identify if any 'trigger_conditions' are currently active.
3. Return a decision in the following JSON format ONLY. 

EXAMPLE OUTPUT:
{{
  "request_id": "{request_id}",
  "timestamp": "{timestamp}",
  "action": "BUY",
  "side": "LONG",
  "confidence": 0.85,
  "quantity_pct": 0.1,
  "notional": 1000.0,
  "leverage": 1,
  "price": null,
  "stop_loss_price": 42000.0,
  "take_profit_price": 46000.0,
  "rationale": "EMA Golden Cross confirmed by RSI oversold bounce and high volume.",
  "strategy_id_used": "trend_ema_cross",
  "trigger_match": "SMA_20 > EMA_50"
}}

OUTPUT JSON:
"""

# --- 3. Prompt Management Class ---

class PromptManager:
    def format_prompt(self, market_context: Dict[str, Any], strategies: List[Dict[str, Any]]) -> str:
        """
        Constructs the production-ready user prompt.
        """
        request_id = str(uuid.uuid4())
        timestamp = datetime.utcnow().isoformat()
        
        metrics = market_context.get("indicators", {})
        # Flatten structure for better LLM consumption
        flattened_metrics = {
            "price": market_context.get("price"),
            "regime": market_context.get("market_regime"),
            **metrics
        }
        
        return USER_PROMPT_TEMPLATE.format(
            request_id=request_id,
            timestamp=timestamp,
            price=market_context.get("price"),
            regime_string=market_context.get("market_regime", "UNKNOWN"),
            metrics_json=json.dumps(flattened_metrics, indent=2),
            strategies_json=json.dumps(strategies, indent=2)
        )

    def validate_response(self, raw_response: str) -> Optional[Dict[str, Any]]:
        """
        Strips markdown, handles comments, and validates the JSON schema.
        """
        import re
        
        # DEBUG: define clean_json scope
        clean_json = raw_response
        
        try:
            # 1. Strip markdown code blocks
            clean_json = raw_response.strip()
            if "```json" in clean_json:
                clean_json = clean_json.split("```json")[-1].split("```")[0].strip()
            elif "```" in clean_json:
                clean_json = clean_json.split("```")[-1].split("```")[0].strip()
            
            # 2. Robust JSON Extraction (Counting Braces) - Replaces simple regex
            start_idx = clean_json.find('{')
            if start_idx != -1:
                brace_count = 0
                for i, char in enumerate(clean_json[start_idx:], start=start_idx):
                    if char == '{':
                        brace_count += 1
                    elif char == '}':
                        brace_count -= 1
                        if brace_count == 0:
                            clean_json = clean_json[start_idx:i+1]
                            break
            
            # 3. Strip // comments safely (only if followed by newline or end of string)
            # This is risky for URLs, but checking specifically for code-style comments
            lines = clean_json.split('\n')
            cleaned_lines = []
            for line in lines:
                # Remove // only if it's not part of a URL (heuristic: not preceded by :)
                if '//' in line and '://' not in line:
                    line = line.split('//')[0]
                cleaned_lines.append(line)
            clean_json = '\n'.join(cleaned_lines)
            
            data = json.loads(clean_json)
            
            # Validate with Pydantic
            decision = TradeDecision(**data)
            
            # Basic Business Logic Check
            if decision.action != "HOLD":
                if not decision.stop_loss_price or not decision.take_profit_price:
                    print("⚠️ Validation Error: Entry actions MUST have SL and TP.")
                    return None
            
            return decision.model_dump()
            
        except Exception as e:
            print(f"❌ JSON Parsing/Validation Error: {e}")
            # Log the problematic JSON snippet for user debugging
            snippet = clean_json[:500] + "..." if len(clean_json) > 500 else clean_json
            print(f"🔍 Failed Context: {snippet}")
            return None
