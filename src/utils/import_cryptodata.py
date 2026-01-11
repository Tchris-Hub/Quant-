
import pandas as pd
import requests
import io
import sys
import os

# Add project root to path to ensure we can import from src
sys.path.append(os.getcwd())
from src.data.storage import DataStore

def import_from_url(url, symbol, timeframe):
    print(f"Downloading data from {url}...")
    headers = {'User-Agent': 'Mozilla/5.0'}
    response = requests.get(url, headers=headers)
    
    if response.status_code != 200:
        print(f"Error: Failed to download. Status code: {response.status_code}")
        return

    # CryptoDataDownload often has a header row like "Row 0: URL..." and then headers on Row 1
    # We'll try to detect the header. Usually checking row 1 (index 1) works.
    content = response.content.decode('utf-8')
    
    # Try reading with header on row 1 (common for their format)
    try:
        df = pd.read_csv(io.StringIO(content), header=1)
        if 'Unix' not in df.columns and 'Date' not in df.columns:
            # Fallback: maybe header is on row 0?
            df = pd.read_csv(io.StringIO(content), header=0)
    except Exception as e:
        print(f"Error parsing CSV: {e}")
        return

    print(f"Raw data shape: {df.shape}")
    print("Columns:", df.columns.tolist())

    # Standardize Column Names
    # Common formats: "Unix", "Date", "Symbol", "Open", "High", "Low", "Close", "Volume", "Volume USDT"
    # Target: timestamp, open, high, low, close, volume (all lowercase)
    
    rename_map = {
        'Unix': 'timestamp',
        'Date': 'date_str', # We'll prefer Unix if available
        'open': 'open', 'Open': 'open',
        'high': 'high', 'High': 'high',
        'low': 'low', 'Low': 'low',
        'close': 'close', 'Close': 'close',
        'Volume': 'volume', 'Volume BTC': 'volume', 'Volume ETH': 'volume', 'Volume SOL': 'volume', 'Volume USDT': 'volume_usdt', 'vol': 'volume'
    }
    
    df.rename(columns=rename_map, inplace=True)
    
    # Validation
    required_cols = ['open', 'high', 'low', 'close', 'volume']
    if not all(col in df.columns for col in required_cols):
        print(f"Error: Missing required columns. Found: {df.columns.tolist()}")
        return

    # Handle Timestamp - Prefer 'date_str' (Date column) as it's more reliable
    if 'date_str' in df.columns:
        print(f"Using Date column for timestamps")
        # Drop any invalid rows first
        df = df.dropna(subset=['date_str'])
        df['timestamp'] = pd.to_datetime(df['date_str'], format='mixed', utc=True)
    elif 'timestamp' in df.columns:
        # Check if seconds or milliseconds
        # Unix timestamps in seconds are ~10 digits (1700000000 = Nov 2023)
        # Unix timestamps in milliseconds are ~13 digits (1700000000000)
        first_ts = df['timestamp'].iloc[0]
        print(f"First timestamp value: {first_ts}")
        
        # If value is larger than year 2100 in seconds (4102444800), it's milliseconds
        if first_ts > 4102444800:
            unit = 'ms'
        else:
            unit = 's'
        
        print(f"Detected timestamp unit: {unit}")
        df['timestamp'] = pd.to_datetime(df['timestamp'], unit=unit, utc=True)
    else:
        print("Error: Could not find timestamp column (need 'Unix' or 'Date')")
        return

    # Sort ascending (CryptoDataDownload is usually Descending)
    df = df.sort_values('timestamp').reset_index(drop=True)

    # Save using DataStore
    ds = DataStore()
    ds.save_candles(df, symbol, timeframe)
    print(f"Successfully saved {len(df)} candles for {symbol} ({timeframe})")

if __name__ == "__main__":
    if len(sys.argv) < 4:
        print("Usage: python src/utils/import_cryptodata.py <URL> <SYMBOL> <TIMEFRAME>")
        print("Example: python src/utils/import_cryptodata.py https://www.cryptodatadownload.com/cdd/Gemini_BTCUSD_1h.csv BTC/USDT 1h")
    else:
        import_from_url(sys.argv[1], sys.argv[2], sys.argv[3])
