import pandas as pd
import os
from datetime import datetime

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

    def load_candles(self, symbol, timeframe, limit=None):
        """Load candles from CSV."""
        filename = self._get_filename(symbol, timeframe)
        if not os.path.exists(filename):
            return pd.DataFrame()
        
        df = pd.read_csv(filename)
        df['timestamp'] = pd.to_datetime(df['timestamp'], utc=True)
        
        if limit:
            return df.tail(limit)
        return df

    def _get_filename(self, symbol, timeframe):
        safe_symbol = symbol.replace('/', '_')
        return os.path.join(self.data_dir, f"{safe_symbol}_{timeframe}.csv")
