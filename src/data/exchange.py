import ccxt
import pandas as pd
from src.config import Config

class ExchangeConnector:
    def __init__(self):
        self.exchange_id = Config.EXCHANGE_ID
        self.symbol = Config.SYMBOL
        self.timeframe = Config.TIMEFRAME
        
        # Initialize exchange
        try:
            exchange_class = getattr(ccxt, self.exchange_id)
        except AttributeError:
            raise ValueError(f"Exchange '{self.exchange_id}' not found in ccxt.")

        self.exchange = exchange_class({
            'apiKey': Config.EXCHANGE_API_KEY,
            'secret': Config.EXCHANGE_SECRET,
            'enableRateLimit': True,
            # 'options': {'defaultType': 'future'} # Uncomment for futures
        })

    def fetch_ohlcv(self, limit=100):
        """
        Fetch historical candles.
        Returns: pd.DataFrame with columns [timestamp, open, high, low, close, volume]
        """
        try:
            ohlcv = self.exchange.fetch_ohlcv(self.symbol, self.timeframe, limit=limit)
            df = pd.DataFrame(ohlcv, columns=['timestamp', 'open', 'high', 'low', 'close', 'volume'])
            df['timestamp'] = pd.to_datetime(df['timestamp'], unit='ms')
            return df
        except Exception as e:
            print(f"Error fetching OHLCV: {e}")
            return pd.DataFrame()

    def fetch_order_book(self, limit=10):
        """Fetch current order book."""
        try:
            return self.exchange.fetch_order_book(self.symbol, limit)
        except Exception as e:
            print(f"Error fetching order book: {e}")
            return {}

    def fetch_balance(self):
        """Fetch account balance."""
        try:
            return self.exchange.fetch_balance()
        except Exception as e:
            print(f"Error fetching balance: {e}")
            return {}
        
    def get_current_price(self):
        """Get the latest price for the symbol."""
        try:
            ticker = self.exchange.fetch_ticker(self.symbol)
            return ticker['last']
        except Exception as e:
            print(f"Error fetching ticker: {e}")
            return None
