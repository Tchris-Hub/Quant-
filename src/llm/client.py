import json
from openai import OpenAI
from src.config import Config

class LLMClient:
    """Unified LLM client supporting both Ollama (local) and DeepSeek (cloud)."""
    
    def __init__(self):
        # Use unified config - works for both Ollama and DeepSeek
        if Config.LLM_PROVIDER == "deepseek":
            # Use legacy DeepSeek config for backwards compatibility
            self.client = OpenAI(
                api_key=Config.DEEPSEEK_API_KEY,
                base_url=Config.DEEPSEEK_BASE_URL
            )
            self.model = "deepseek-chat"
        else:
            # Use Ollama (default)
            self.client = OpenAI(
                api_key=Config.LLM_API_KEY,
                base_url=Config.LLM_BASE_URL
            )
            self.model = Config.LLM_MODEL
        
        self.provider = Config.LLM_PROVIDER
        print(f"✓ LLM Client initialized: {self.provider} / {self.model}")

    def get_trading_signal(self, market_context):
        """
        Send market context to LLM and get a structured trading signal.
        """
        system_prompt = self._get_system_prompt()
        user_prompt = self._get_user_prompt(market_context)

        try:
            # Ollama may not support response_format, so we handle it gracefully
            kwargs = {
                "model": self.model,
                "messages": [
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt},
                ],
                "temperature": 0.0,
            }
            
            # Only add response_format for DeepSeek (Ollama handles JSON via prompt)
            if self.provider == "deepseek":
                kwargs["response_format"] = {"type": "json_object"}
            
            response = self.client.chat.completions.create(**kwargs)
            
            content = response.choices[0].message.content
            return self._parse_response(content)
            
        except Exception as e:
            print(f"Error calling {self.provider}: {e}")
            return None

    def _get_system_prompt(self):
        return """
You are an expert crypto trading analyst and risk manager. 
Your job is to analyze market data and provide a clear TRADING SIGNAL in JSON format.
You must strictly follow risk management rules and adapt your strategy based on the Market Regime.

Market Regime Logic:
1. TRENDING_BULLISH: 
   - Strategy: Trend Following / Momentum.
   - Look for: Rejections from support (EMA_20/50), Breakouts, RSI > 50.
   - Avoid: Shorting unless clear reversal pattern.
2. TRENDING_BEARISH:
   - Strategy: Trend Following / Momentum.
   - Look for: Rejections from resistance, Breakdowns, RSI < 50.
   - Avoid: Buying unless clear reversal pattern.
3. RANGING:
   - Strategy: Mean Reversion.
   - Look for: Buy at Support (Low RSI), Sell at Resistance (High RSI).
   - Avoid: Breakout trades (likely false).

Output Format:
{
  "action": "buy" | "sell" | "hold",
  "confidence": float (0.0 to 1.0),
  "size_percent": float (0.01 to 1.0),
  "limit_price": float (optional, 0 if market),
  "stop_loss": float,
  "take_profit": float,
  "reason": "string explanation including regime analysis"
}

Rules:
1. "action" must be one of "buy", "sell", "hold".
2. "confidence" must be high (> 0.7) to trade.
3. "size_percent" must not exceed 0.05 (5% of equity) per trade.
4. "stop_loss" and "take_profit" are mandatory for "buy"/"sell".
"""

    def _get_user_prompt(self, context):
        return f"""
Analyze the following market context for {Config.SYMBOL}:

{json.dumps(context, indent=2)}

Provide your trading decision in JSON.
"""

    def _parse_response(self, content):
        try:
            # Try to extract JSON from response (Ollama may include extra text)
            content = content.strip()
            # Find JSON object boundaries
            start_idx = content.find('{')
            end_idx = content.rfind('}') + 1
            if start_idx != -1 and end_idx > start_idx:
                content = content[start_idx:end_idx]
            
            data = json.loads(content)
            # Basic validation
            required_keys = ["action", "confidence", "size_percent", "stop_loss", "take_profit", "reason"]
            for key in required_keys:
                if key not in data:
                    print(f"Missing key in LLM response: {key}")
                    return None
            return data
        except json.JSONDecodeError:
            print(f"Failed to decode JSON from LLM: {content[:200]}...")
            return None

    def get_expert_decision(self, system_prompt: str, user_prompt: str):
        """
        Sends custom prompts to the LLM and returns the raw content.
        Validation and parsing happen in the PromptManager.
        """
        try:
            kwargs = {
                "model": self.model,
                "messages": [
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt},
                ],
                "temperature": 0.0,
            }
            
            if self.provider == "deepseek":
                kwargs["response_format"] = {"type": "json_object"}
            
            response = self.client.chat.completions.create(**kwargs)
            return response.choices[0].message.content
            
        except Exception as e:
            print(f"Error in get_expert_decision: {e}")
            return None
