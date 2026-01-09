import pandas as pd
import os
import warnings
from datetime import datetime

# Suppress pandas datetime parsing warnings
warnings.filterwarnings('ignore', category=UserWarning, module='pandas')

class DataStore:
    def __init__(self, data_dir="data"):
        self.data_dir = data_dir
        if not os.path.exists(self.data_dir):
            os.makedirs(self.data_dir)

    def save_candles(self, df, symbol, timeframe):
        """Save candles to CSV."""
        if df.empty:
            return
        
        # Ensure incoming df is UTC
        df = df.copy()
        df['timestamp'] = pd.to_datetime(df['timestamp'], utc=True)
        
        filename = self._get_filename(symbol, timeframe)
        # If file exists, append new data and drop duplicates
        if os.path.exists(filename):
            existing_df = pd.read_csv(filename)
            existing_df['timestamp'] = pd.to_datetime(existing_df['timestamp'], utc=True)
            combined = pd.concat([existing_df, df])
            combined = combined.drop_duplicates(subset=['timestamp'], keep='last')
            combined = combined.sort_values('timestamp')
            combined.to_csv(filename, index=False)
        else:
            df.to_csv(filename, index=False)

    def load_candles(self, symbol, timeframe, limit=None, start_date=None, end_date=None):
        """
        Load candles from CSV with optional filtering and validation.
        """
        filename = self._get_filename(symbol, timeframe)
        if not os.path.exists(filename):
            print(f"[DataStore] Warning: File {filename} not found.")
            return pd.DataFrame()
        
        df = pd.read_csv(filename)
        df['timestamp'] = pd.to_datetime(df['timestamp'], utc=True, format='ISO8601')
        
        # 1. Validation Logic (Data Integrity)
        if not df.empty:
            # Check for High >= Low, High >= Open, High >= Close
            invalid = (df['high'] < df['low']) | (df['high'] < df['open']) | (df['high'] < df['close'])
            if invalid.any():
                print(f"[DataStore] Warning: Found {invalid.sum()} invalid OHLCV rows. Cleaning...")
                df.loc[invalid, 'high'] = df[['open', 'close', 'high']].max(axis=1)
                df.loc[invalid, 'low'] = df[['open', 'close', 'low']].min(axis=1)

        # 2. Slice by Date
        if start_date:
            start_ts = pd.to_datetime(start_date, utc=True)
            df = df[df['timestamp'] >= start_ts]
        if end_date:
            end_ts = pd.to_datetime(end_date, utc=True)
            df = df[df['timestamp'] <= end_ts]
        
        # 3. Limit
        if limit and not df.empty:
            return df.tail(limit)
            
        return df.reset_index(drop=True)

    def _get_filename(self, symbol, timeframe):
        safe_symbol = symbol.replace('/', '_')
        return os.path.join(self.data_dir, f"{safe_symbol}_{timeframe}.csv")
