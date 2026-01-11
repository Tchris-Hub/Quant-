import pandas as pd
import pandas_ta as ta
import json

class FeatureEngineer:
    def __init__(self):
        pass

    def add_indicators(self, df):
        """
        Add technical indicators to the DataFrame.
        """
        if df.empty:
            return df
            
        # 0. Clean potential duplicates from source file
        cols_to_drop = ['RSI', 'ATR', 'SMA_20', 'EMA_50', 'EMA_200', 'ADX_14', 'DMP_14', 'DMN_14']
        macd_cols = ['MACD_12_26_9', 'MACDh_12_26_9', 'MACDs_12_26_9']
        bb_cols = ['BBL_5_2.0_2.0', 'BBM_5_2.0_2.0', 'BBU_5_2.0_2.0', 'BBB_5_2.0_2.0', 'BBP_5_2.0_2.0']
        
        existing = df.columns.tolist()
        to_remove = [c for c in cols_to_drop + macd_cols + bb_cols if c in existing]
        if to_remove:
            df = df.drop(columns=to_remove)

        # 1. Calculate Indicators
        # RSI
        df['RSI'] = ta.rsi(df['close'], length=14)
        
        # MACD
        macd = ta.macd(df['close'])
        if macd is not None:
            df = pd.concat([df, macd], axis=1)
        
        # Bollinger Bands
        bbands = ta.bbands(df['close'])
        if bbands is not None:
            df = pd.concat([df, bbands], axis=1)
        
        # ATR
        df['ATR'] = ta.atr(df['high'], df['low'], df['close'])
        
        # ADX (Trend Strength)
        try:
            adx = ta.adx(df['high'], df['low'], df['close'])
            if adx is not None and not adx.empty:
                df = pd.concat([df, adx], axis=1)
        except Exception as e:
            print(f"Error calculating ADX: {e}")

        # SMA / EMA
        df['SMA_20'] = ta.sma(df['close'], length=20)
        df['EMA_50'] = ta.ema(df['close'], length=50)
        df['EMA_200'] = ta.ema(df['close'], length=200)
        
        return df

    def _serialize_candles(self, df):
        """
        Convert DataFrame to JSON-serializable format.
        Converts pandas Timestamp objects to strings.
        """
        temp_df = df.copy()
        if temp_df.index.name == 'timestamp':
            temp_df = temp_df.reset_index()
            
        candles = temp_df[['timestamp', 'open', 'high', 'low', 'close', 'volume']].copy()
        candles['timestamp'] = candles['timestamp'].astype(str)
        return candles.to_dict(orient='records')
    
    def format_market_context(self, df, order_book=None, balance=None):
        """
        Format the latest market data into a JSON structure for the LLM.
        """
        if df.empty:
            return {}

        latest = df.iloc[-1]
        
        # Determine Market Regime
        # ADX > 25 implies Trend. ADX < 20 implies Range.
        regime = "NEUTRAL"
        adx_val = latest.get('ADX_14')
        if pd.notna(adx_val):
            if adx_val > 25:
                # Check trend direction using EMA
                ema_50 = latest.get('EMA_50')
                close = latest.get('close')
                direction = "BULLISH" if (ema_50 and close > ema_50) else "BEARISH"
                regime = f"TRENDING_{direction}"
            elif adx_val < 20:
                regime = "RANGING"
        
        # Basic Market Data
        timestamp_val = latest.name if df.index.name == 'timestamp' else latest.get('timestamp')
        
        context = {
            "timestamp": str(timestamp_val),
            "symbol": "BTC/USDT", # Placeholder, ideally passed in
            "price": latest['close'],
            "market_regime": regime,
            "indicators": {
                "RSI": round(latest['RSI'], 2) if pd.notna(latest['RSI']) else None,
                "MACD": round(latest['MACD_12_26_9'], 2) if 'MACD_12_26_9' in latest and pd.notna(latest['MACD_12_26_9']) else None,
                "ATR": round(latest['ATR'], 2) if pd.notna(latest['ATR']) else None,
                "ADX": round(adx_val, 2) if pd.notna(adx_val) else None,
                "SMA_20": round(latest['SMA_20'], 2) if pd.notna(latest['SMA_20']) else None,
                "EMA_50": round(latest['EMA_50'], 2) if pd.notna(latest['EMA_50']) else None,
            },
            "recent_candles": self._serialize_candles(df.tail(5))
        }

        # Order Book Context (Simplified)
        if order_book:
            bids = order_book.get('bids', [])[:3] # Top 3 bids
            asks = order_book.get('asks', [])[:3] # Top 3 asks
            context['order_book'] = {
                "top_bids": bids,
                "top_asks": asks,
                "spread": asks[0][0] - bids[0][0] if bids and asks else None
            }

        # Account Context
        if balance:
            usdt_free = balance.get('USDT', {}).get('free', 0)
            context['account'] = {
                "USDT_free": usdt_free
            }

        return context
