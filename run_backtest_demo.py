import pandas as pd
from src.engine.backtester import Backtester

def regime_aware_strategy(df):
    """
    Simulates the 'AI Option A' logic:
    1. Checks Market Regime (Trending vs Ranging) using ADX.
    2. Adapts Strategy accordingly.
    """
    if len(df) < 50:
        return None
        
    latest = df.iloc[-1]
    
    # Safe column access helper
    def safe_get(col, default=0):
        if col in latest.index and pd.notna(latest[col]):
            return latest[col]
        return default
    
    # 1. Regime Detection
    adx = safe_get('ADX_14', 0)
    rsi = safe_get('RSI', 50)
    ema_50 = safe_get('EMA_50', 0)
    close = latest['close']
    
    # 2. Strategy Logic
    if adx > 25:
        # --- TRENDING REGIME (Momentum) ---
        # Strategy: Buy Dips in Uptrend, Sell Rallies in Downtrend
        
        # Bullish Trend
        if ema_50 > 0 and close > ema_50:
            # Buy if we are above EMA and RSI is healthy (40-70)
            if 40 < rsi < 70:
                 return {
                    'action': 'buy',
                    'size_percent': 0.1, 
                    'stop_loss': close * 0.97, # Tighter stop in trend
                    'take_profit': close * 1.05,
                    'reason': f'TRENDING_BULLISH (ADX={adx:.1f}, RSI={rsi:.1f})'
                }
        # Bearish Trend
        elif ema_50 > 0 and close < ema_50:
            if 30 < rsi < 60:
                return {
                    'action': 'sell',
                    'size_percent': 1.0,
                    'reason': f'TRENDING_BEARISH (ADX={adx:.1f}, RSI={rsi:.1f})'
                }
                
    elif adx < 20:
        # --- RANGING REGIME (Mean Reversion) ---
        # Strategy: Buy Support (Low RSI), Sell Resistance (High RSI)
        if rsi < 30:
             return {
                'action': 'buy',
                'size_percent': 0.1,
                'stop_loss': close * 0.95, # Wider stop for range
                'take_profit': close * 1.03, # Quick scalp
                'reason': f'RANGING_OVERSOLD (ADX={adx:.1f}, RSI={rsi:.1f})'
            }
        elif rsi > 70:
            return {
                'action': 'sell',
                'size_percent': 1.0,
                'reason': f'RANGING_OVERBOUGHT (ADX={adx:.1f}, RSI={rsi:.1f})'
            }
            
    return None

if __name__ == "__main__":
    # Initialize Backtester with professional frictions
    bt = Backtester(
        symbols=["BTC/USDT", "ETH/USDT"], # Multi-asset support 
        timeframe="1h", 
        initial_capital=10000.0,
        fee_pct=0.001,       # 0.1% Fee
        slippage_pct=0.0005, # 0.05% Slippage
        latency_ms=200       # 200ms Simulated Delay
    )
    
    # Run simulation with AI-Logic Strategy
    bt.run(test_strategy=regime_aware_strategy)
