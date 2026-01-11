import pandas as pd
import pandas_ta as ta

class RegimeManager:
    """
    Deterministic engine to classify the 'Price Moment' (Market Regime).
    Outputs a structured regime string/dict for LLM consumption.
    """
    def __init__(self):
        pass

    def analyze_regime(self, df):
        """
        Analyzes the DataFrame to determine the current market regime.
        Returns a dict with readable tags and metrics.
        """
        if df.empty or len(df) < 200:
            return {
                "regime_string": "INSUFFICIENT_DATA",
                "details": {}
            }

        latest = df.iloc[-1]
        
        # --- 1. Trend Analysis ---
        # ADX > 25 = Trending
        adx = latest.get('ADX_14')
        trend_strength = "WEAK"
        if adx is not None:
            if adx > 35: trend_strength = "STRONG"
            elif adx > 20: trend_strength = "MODERATE"
        
        # Direction: Price vs EMA 200 vs EMA 50
        price = latest['close']
        ema_200 = latest.get('EMA_200', 0)
        ema_50 = latest.get('EMA_50', 0)
        
        direction = "NEUTRAL"
        if price > ema_50 > ema_200:
            direction = "BULLISH"
        elif price < ema_50 < ema_200:
            direction = "BEARISH"
        
        # --- 2. Volatility Analysis ---
        # BB Width or ATR ratio
        # Simplified: Using ATR/Price ratio relative to recent history could be better, 
        # but for now we'll use a placeholder or derived metric if available.
        # Let's use ATR relative to close price as %
        atr = latest.get('ATR')
        volatility = "NORMAL"
        if atr:
            vol_pct = (atr / price) * 100
            if vol_pct > 2.0: volatility = "HIGH_VOLATILE"
            elif vol_pct < 0.5: volatility = "LOW_VOLATILE"

        # --- 3. Liquidity/Volume ---
        # Current volume vs SMA_20 volume
        volume = latest.get('volume')
        # We need volume SMA if not present
        # Assuming FeatureEngineer adds it or we calc it here safely?
        # Let's perform a quick rolling avg if needed or assume feature engineering done.
        # Safe fallback:
        vol_sma = df['volume'].rolling(20).mean().iloc[-1]
        
        liquidity = "NORMAL"
        if volume and vol_sma:
            if volume > vol_sma * 1.5: liquidity = "HIGH_VOLUME"
            elif volume < vol_sma * 0.5: liquidity = "LOW_VOLUME"

        # --- Construct Regime String ---
        # e.g. "TREND: BULLISH (STRONG) | VOL: NORMAL | LIQ: HIGH"
        regime_string = f"TREND: {direction} ({trend_strength}) | VOL: {volatility} | LIQ: {liquidity}"
        
        return {
            "regime_string": regime_string,
            "trend": direction,
            "trend_strength": trend_strength,
            "volatility": volatility,
            "liquidity": liquidity,
            "metrics": {
                "adx": round(adx, 2) if adx else 0,
                "price_vs_ema200": round((price - ema_200) / ema_200 * 100, 2) if ema_200 else 0
            }
        }
