import asyncio
import json
import threading
import time
from datetime import datetime
from collections import deque
import websockets
import pandas as pd
from src.config import Config


class KrakenWebSocketConnector:
    """
    WebSocket connector for Kraken API v2.
    Handles real-time market data streaming with automatic reconnection.
    """
    
    def __init__(self):
        self.ws_url = "wss://ws.kraken.com/v2"
        self.symbol = Config.SYMBOL  # Keep slash format: BTC/USDT (Kraken v2 uses readable format)
        self.timeframe = self._convert_timeframe(Config.TIMEFRAME)
        
        # Thread-safe data storage
        self._lock = threading.Lock()
        self._ticker_data = {}
        self._ohlc_buffer = deque(maxlen=500)  # Store last 500 candles
        self._order_book = {'bids': [], 'asks': []}
        self._trades = deque(maxlen=100)
        
        # Connection state
        self._connected = False
        self._running = False
        self._ws = None
        self._loop = None
        self._thread = None
        
        # Configuration
        self.reconnect_delay = int(Config.WS_RECONNECT_DELAY)
        self.ping_interval = int(Config.WS_PING_INTERVAL)
        self.order_book_depth = int(Config.ORDER_BOOK_DEPTH)
        
        print(f"[WebSocket] Initialized for {self.symbol} on {Config.TIMEFRAME} timeframe")
    
    def _convert_timeframe(self, tf):
        """Convert CCXT timeframe to Kraken format."""
        mapping = {
            '1m': 1, '5m': 5, '15m': 15, '30m': 30,
            '1h': 60, '4h': 240, '1d': 1440, '1w': 10080
        }
        return mapping.get(tf, 60)  # Default to 1h
    
    def start(self):
        """Start WebSocket connection in background thread."""
        if self._running:
            print("[WebSocket] Already running")
            return
        
        self._running = True
        self._thread = threading.Thread(target=self._run_async_loop, daemon=True)
        self._thread.start()
        
        # Wait for initial connection
        timeout = 10
        start_time = time.time()
        while not self._connected and time.time() - start_time < timeout:
            time.sleep(0.1)
        
        if self._connected:
            print("[WebSocket] ✓ Connected and subscribed")
        else:
            print("[WebSocket] ⚠ Connection timeout, will retry in background")
    
    def stop(self):
        """Stop WebSocket connection."""
        print("[WebSocket] Stopping...")
        self._running = False
        if self._thread:
            self._thread.join(timeout=5)
        print("[WebSocket] Stopped")
    
    def _run_async_loop(self):
        """Run asyncio event loop in thread."""
        self._loop = asyncio.new_event_loop()
        asyncio.set_event_loop(self._loop)
        
        while self._running:
            try:
                self._loop.run_until_complete(self._connect_and_subscribe())
            except Exception as e:
                print(f"[WebSocket] Connection error: {e}")
                self._connected = False
                if self._running:
                    print(f"[WebSocket] Reconnecting in {self.reconnect_delay}s...")
                    time.sleep(self.reconnect_delay)
    
    async def _connect_and_subscribe(self):
        """Connect to WebSocket and subscribe to channels."""
        try:
            print(f"[WebSocket] Attempting connection to {self.ws_url}...")
            async with websockets.connect(
                self.ws_url, 
                ping_interval=self.ping_interval,
                open_timeout=10,  # 10 second timeout for connection
                close_timeout=5
            ) as ws:
                self._ws = ws
                self._connected = True
                print(f"[WebSocket] ✓ Connected to {self.ws_url}")
                
                # Subscribe to channels
                await self._subscribe_ticker()
                await self._subscribe_ohlc()
                await self._subscribe_order_book()
                await self._subscribe_trades()
                
                # Listen for messages
                async for message in ws:
                    if not self._running:
                        break
                    await self._handle_message(message)
                    
        except asyncio.TimeoutError:
            print("[WebSocket] ✗ Connection timeout - network may be blocking WebSocket connections")
            print("[WebSocket] Check firewall, VPN, or proxy settings")
            print("[WebSocket] Bot will use REST API fallback")
            self._connected = False
        except websockets.exceptions.ConnectionClosed:
            print("[WebSocket] Connection closed")
            self._connected = False
        except OSError as e:
            print(f"[WebSocket] ✗ Network error: {e}")
            print("[WebSocket] Possible firewall/proxy blocking WebSocket connections")
            print("[WebSocket] Bot will use REST API fallback")
            self._connected = False
        except Exception as e:
            print(f"[WebSocket] ✗ Error: {type(e).__name__}: {e}")
            self._connected = False
            raise
    
    async def _subscribe_ticker(self):
        """Subscribe to ticker channel."""
        subscription = {
            "method": "subscribe",
            "params": {
                "channel": "ticker",
                "symbol": [self.symbol]
            }
        }
        await self._ws.send(json.dumps(subscription))
        print(f"[WebSocket] Subscribed to ticker: {self.symbol}")
    
    async def _subscribe_ohlc(self):
        """Subscribe to OHLC (candlestick) channel."""
        subscription = {
            "method": "subscribe",
            "params": {
                "channel": "ohlc",
                "symbol": [self.symbol],
                "interval": self.timeframe
            }
        }
        await self._ws.send(json.dumps(subscription))
        print(f"[WebSocket] Subscribed to OHLC: {self.symbol} @ {Config.TIMEFRAME}")
    
    async def _subscribe_order_book(self):
        """Subscribe to order book channel."""
        subscription = {
            "method": "subscribe",
            "params": {
                "channel": "book",
                "symbol": [self.symbol],
                "depth": self.order_book_depth
            }
        }
        await self._ws.send(json.dumps(subscription))
        print(f"[WebSocket] Subscribed to order book: {self.symbol} (depth={self.order_book_depth})")
    
    async def _subscribe_trades(self):
        """Subscribe to trades channel."""
        subscription = {
            "method": "subscribe",
            "params": {
                "channel": "trade",
                "symbol": [self.symbol]
            }
        }
        await self._ws.send(json.dumps(subscription))
        print(f"[WebSocket] Subscribed to trades: {self.symbol}")
    
    async def _handle_message(self, message):
        """Handle incoming WebSocket messages."""
        try:
            data = json.loads(message)
            
            # Debug: Print first few messages to understand format
            if not hasattr(self, '_debug_count'):
                self._debug_count = 0
            if self._debug_count < 5:
                print(f"[WebSocket DEBUG] Message: {json.dumps(data, indent=2)[:500]}")
                self._debug_count += 1
            
            # Handle subscription confirmations
            if data.get('method') == 'subscribe':
                if data.get('success'):
                    print(f"[WebSocket] ✓ Subscription confirmed: {data.get('result', {}).get('channel')}")
                else:
                    print(f"[WebSocket] ✗ Subscription failed: {data.get('error')}")
                return
            
            # Handle channel data
            channel = data.get('channel')
            if channel == 'ticker':
                self._handle_ticker(data)
            elif channel == 'ohlc':
                self._handle_ohlc(data)
            elif channel == 'book':
                self._handle_order_book(data)
            elif channel == 'trade':
                self._handle_trade(data)
            elif data.get('method') == 'heartbeat':
                # Heartbeat received
                pass
            
        except json.JSONDecodeError:
            print(f"[WebSocket] Invalid JSON: {message}")
        except Exception as e:
            print(f"[WebSocket] Message handling error: {e}")
    
    def _handle_ticker(self, data):
        """Process ticker data."""
        with self._lock:
            ticker_data = data.get('data', [{}])[0]
            # Kraken v2 API field names: bid, ask, last, volume, vwap, low, high
            self._ticker_data = {
                'symbol': ticker_data.get('symbol'),
                'last': ticker_data.get('last', 0),
                'bid': ticker_data.get('bid', 0),
                'ask': ticker_data.get('ask', 0),
                'volume': ticker_data.get('volume', 0),
                'vwap': ticker_data.get('vwap', 0),
                'low': ticker_data.get('low', 0),
                'high': ticker_data.get('high', 0),
                'timestamp': datetime.now()
            }
    
    def _handle_ohlc(self, data):
        """Process OHLC (candlestick) data."""
        with self._lock:
            for candle_data in data.get('data', []):
                # Kraken v2 timestamp is in RFC3339 format, not unix seconds
                candle = {
                    'timestamp': pd.to_datetime(candle_data.get('timestamp')),
                    'open': candle_data.get('open', 0),
                    'high': candle_data.get('high', 0),
                    'low': candle_data.get('low', 0),
                    'close': candle_data.get('close', 0),
                    'volume': candle_data.get('volume', 0),
                }
                
                # Add or update candle in buffer
                # Remove existing candle with same timestamp if exists
                self._ohlc_buffer = deque(
                    [c for c in self._ohlc_buffer if c['timestamp'] != candle['timestamp']],
                    maxlen=500
                )
                self._ohlc_buffer.append(candle)
    
    def _handle_order_book(self, data):
        """Process order book data."""
        with self._lock:
            book_data = data.get('data', [{}])[0]
            
            # Update bids and asks - already in correct format [price, volume]
            if 'bids' in book_data:
                self._order_book['bids'] = [
                    [bid['price'], bid['qty']] 
                    for bid in book_data['bids']
                ]
            
            if 'asks' in book_data:
                self._order_book['asks'] = [
                    [ask['price'], ask['qty']] 
                    for ask in book_data['asks']
                ]
    
    def _handle_trade(self, data):
        """Process trade data."""
        with self._lock:
            for trade_data in data.get('data', []):
                # Kraken v2 timestamp is in RFC3339 format
                trade = {
                    'timestamp': pd.to_datetime(trade_data.get('timestamp')),
                    'price': trade_data.get('price', 0),
                    'volume': trade_data.get('qty', 0),
                    'side': trade_data.get('side')
                }
                self._trades.append(trade)
    
    # Public API for main bot
    
    def is_connected(self):
        """Check if WebSocket is connected."""
        return self._connected
    
    def get_ticker(self):
        """Get latest ticker data."""
        with self._lock:
            return self._ticker_data.copy() if self._ticker_data else None
    
    def get_cached_ohlcv(self, limit=100):
        """
        Get cached OHLCV data as DataFrame.
        Returns: pd.DataFrame with columns [timestamp, open, high, low, close, volume]
        """
        with self._lock:
            if not self._ohlc_buffer:
                return pd.DataFrame()
            
            # Convert deque to DataFrame
            df = pd.DataFrame(list(self._ohlc_buffer))
            df = df.sort_values('timestamp')
            
            # Return last N candles
            if limit:
                df = df.tail(limit)
            
            return df.reset_index(drop=True)
    
    def get_cached_order_book(self):
        """Get cached order book."""
        with self._lock:
            return {
                'bids': self._order_book['bids'].copy(),
                'asks': self._order_book['asks'].copy()
            }
    
    def get_recent_trades(self, limit=20):
        """Get recent trades."""
        with self._lock:
            trades = list(self._trades)
            return trades[-limit:] if trades else []
    
    def get_current_price(self):
        """Get current price from ticker."""
        ticker = self.get_ticker()
        return ticker['last'] if ticker else None
    
    def get_stats(self):
        """Get connection statistics."""
        return {
            'connected': self._connected,
            'symbol': self.symbol,
            'timeframe': Config.TIMEFRAME,
            'candles_cached': len(self._ohlc_buffer),
            'order_book_depth': len(self._order_book['bids']),
            'recent_trades': len(self._trades)
        }
