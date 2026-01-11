import pandas as pd
from src.engine.backtester import Backtester

def regime_aware_strategy(df):
    """
    Simulates the 'AI Option A' logic:
    1. Checks Market Regime (Trending vs Ranging).
    2. Adapts Strategy accordingly.
    """
    if len(df) < 50:
        return None
        
    latest = df.iloc[-1]
    
    # 1. Indicator Retrieval
    adx = latest.get('ADX_14', 0)
    rsi = latest.get('RSI', 50)
    ema_50 = latest.get('EMA_50', 0)
    ema_200 = latest.get('EMA_200', 0)
    atr = latest.get('ATR', latest['close'] * 0.02)
    macd = latest.get('MACD_12_26_9', 0)
    macd_signal = latest.get('MACDs_12_26_9', 0)
    close = latest['close']
    
    # 2. Regime Classification
    # Only trade in very strong trends (ADX > 35) or clear ranges
    is_trending_strong = adx > 35
    is_bullish = ema_50 > ema_200 if (ema_50 and ema_200) else False
    
    # 3. Strategy Logic
    if is_trending_strong:
        if is_bullish:
            # Bullish: Buy deeper pullbacks. Use Limit orders for better fees.
            if close > ema_50 and 30 < rsi < 45 and macd > macd_signal:
                return {
                    'action': 'buy',
                    'size_percent': 0.1,
                    'stop_loss': close - (atr * 3.5),
                    'take_profit': close + (atr * 7.0),
                    'order_type': 'limit',
                    'confidence': 0.9,
                    'reason': f'STRONG_TREND_PULLBACK (ADX={adx:.1f})'
                }
            # Exit on extreme overbought
            elif rsi > 85:
                 return {
                    'action': 'sell',
                    'size_percent': 1.0,
                    'order_type': 'limit',
                    'reason': 'TREND_OVERBOUGHT_EXIT'
                }
    elif adx < 15: # Narrower range requirement
        # Strategy: Mean Reversion
        if rsi < 20: 
             return {
                'action': 'buy',
                'size_percent': 0.05,
                'stop_loss': close - (atr * 2.0),
                'take_profit': close + (atr * 4.0),
                'order_type': 'limit',
                'reason': f'V_LOW_RSI (RSI={rsi:.1f})'
            }
        elif rsi > 80:
            return {
                'action': 'sell',
                'size_percent': 1.0,
                'order_type': 'limit',
                'reason': f'V_HIGH_RSI (RSI={rsi:.1f})'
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
