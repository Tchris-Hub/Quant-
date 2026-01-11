import pandas as pd
import json
import os
from src.engine.strategy_layer import BaseStrategy
from src.llm.client import LLMClient
from src.engine.features import FeatureEngineer
from src.engine.regime_manager import RegimeManager
from src.llm.retriever import StrategyRetriever
from src.llm.prompts import PromptManager, SYSTEM_PROMPT
from src.llm.logger import DecisionLogger

class AIEnhancedStrategy(BaseStrategy):
    """
    Expert Trading Strategy that uses:
    1. Regime Detection (Deterministic)
    2. Strategy Retrieval (Semantic)
    3. Contextual Prompting (Pydantic Schema)
    4. Deterministic Logging (For Fine-tuning)
    """
    def __init__(self, name="Expert_Trading_LLM"):
        super().__init__(name)
        self.llm = LLMClient()
        self.feature_engineer = FeatureEngineer()
        self.regime_manager = RegimeManager()
        
        # Load Codex
        codex_path = os.path.join(os.getcwd(), "src", "data", "strategy_manifest.json")
        self.retriever = StrategyRetriever(codex_path)
        
        self.prompt_manager = PromptManager()
        self.logger = DecisionLogger()
        self.call_count = 0

    def generate_signal(self, df):
        if df.empty or len(df) < 200:
            return {'action': 'hold', 'reason': 'Insufficient history (>200 candles required)'}

        latest = df.iloc[-1]
        
        # --- PRE-FILTER (Intelligence Gating) ---
        # To avoid making 72,000 LLM calls (at 60s each), we only ask the AI for advice
        # if a technical strategy trigger is *potentiallly* active.
        potential_setup = False
        
        rsi = latest.get('RSI', 50)
        adx = latest.get('ADX_14', 0)
        # Check for RSI mean reversion setup
        if rsi < 35 or rsi > 65:
            potential_setup = True
        
        # Check for Trend Following setup (EMA/SMA crossover or close to it)
        sma_20 = latest.get('SMA_20', 0)
        ema_50 = latest.get('EMA_50', 0)
        if abs(sma_20 - ema_50) / ema_50 < 0.005: # Within 0.5% of crossover
            potential_setup = True
            
        # Check for Volatility (BB breakout)
        if 'UpperBB' in latest and 'LowerBB' in latest:
            if latest['close'] > latest['UpperBB'] or latest['close'] < latest['LowerBB']:
                potential_setup = True

        if not potential_setup:
            return {'action': 'hold', 'reason': 'Pre-filter: No potential trigger detected.'}

        # 1. Detect Regime
        regime_data = self.regime_manager.analyze_regime(df)
        regime_str = regime_data['regime_string']
        
        # 2. Retrieve Relevant Strategies (Top 3)
        top_strategies = self.retriever.retrieve_top_k(regime_str)
        
        # 3. Format Context
        market_context = self.feature_engineer.format_market_context(df)
        market_context['market_regime'] = regime_str 
        
        # 4. Create Production Prompt
        user_prompt = self.prompt_manager.format_prompt(market_context, top_strategies)
        
        # 5. Call LLM (Phi-3.5)
        self.call_count += 1
        raw_response = self.llm.get_expert_decision(SYSTEM_PROMPT, user_prompt)
        
        if not raw_response:
            return {'action': 'hold', 'reason': 'LLM Timeout/Error'}
        
        # 6. Validate & Parse
        parsed_decision = self.prompt_manager.validate_response(raw_response)
        
        # 7. Log Everything (The Fine-Tuning Gold Dataset)
        self.logger.log_decision(
            market_context=market_context,
            prompt=user_prompt,
            raw_response=raw_response,
            parsed_decision=parsed_decision
        )
        
        if parsed_decision:
            decision = parsed_decision.copy()
            decision['action'] = decision['action'].lower() 
            # Attach the prompt for dataset harvesting
            decision['prompt_sent_for_logging'] = user_prompt 
            return decision
        
        return {'action': 'hold', 'reason': 'LLM response failed validation'}
