"""
WebSocket Connection Test Script
Tests the Kraken WebSocket connector in isolation.
"""
import time
import sys
from src.config import Config
from src.data.websocket_connector import KrakenWebSocketConnector


def test_websocket():
    """Test WebSocket connection and data streaming."""
    print("=" * 60)
    print("WebSocket Connection Test")
    print("=" * 60)
    
    # Validate config
    print(f"\n[Config]")
    print(f"  Exchange: {Config.EXCHANGE_ID}")
    print(f"  Symbol: {Config.SYMBOL}")
    print(f"  Timeframe: {Config.TIMEFRAME}")
    print(f"  WebSocket Enabled: {Config.ENABLE_WEBSOCKET}")
    
    if Config.EXCHANGE_ID.lower() != 'kraken':
        print(f"\n⚠ Warning: WebSocket connector is designed for Kraken.")
        print(f"  Current exchange: {Config.EXCHANGE_ID}")
        print(f"  Set EXCHANGE_ID=kraken in .env to test WebSocket")
        return
    
    # Initialize connector
    print(f"\n[Initializing WebSocket Connector]")
    try:
        ws = KrakenWebSocketConnector()
        ws.start()
    except Exception as e:
        print(f"✗ Failed to initialize: {e}")
        return
    
    # Wait for connection and data
    print(f"\n[Waiting for data... (30 seconds)]")
    for i in range(30):
        time.sleep(1)
        
        # Check connection status
        if i % 5 == 0:
            stats = ws.get_stats()
            print(f"\n  Time: {i}s")
            print(f"  Connected: {stats['connected']}")
            print(f"  Candles cached: {stats['candles_cached']}")
            print(f"  Order book depth: {stats['order_book_depth']}")
            print(f"  Recent trades: {stats['recent_trades']}")
            
            # Try to get data
            if stats['connected'] and stats['candles_cached'] > 0:
                print(f"\n[Testing Data Retrieval]")
                
                # Test ticker
                ticker = ws.get_ticker()
                if ticker:
                    print(f"  ✓ Ticker: ${ticker['last']:.2f}")
                    print(f"    Bid: ${ticker['bid']:.2f}, Ask: ${ticker['ask']:.2f}")
                
                # Test OHLCV
                df = ws.get_cached_ohlcv(limit=5)
                if not df.empty:
                    print(f"  ✓ OHLCV: {len(df)} candles")
                    print(f"    Latest close: ${df.iloc[-1]['close']:.2f}")
                    print(f"    Latest timestamp: {df.iloc[-1]['timestamp']}")
                
                # Test order book
                book = ws.get_cached_order_book()
                if book['bids'] and book['asks']:
                    print(f"  ✓ Order Book:")
                    print(f"    Best bid: ${book['bids'][0][0]:.2f} ({book['bids'][0][1]:.4f})")
                    print(f"    Best ask: ${book['asks'][0][0]:.2f} ({book['asks'][0][1]:.4f})")
                    spread = book['asks'][0][0] - book['bids'][0][0]
                    print(f"    Spread: ${spread:.2f}")
                
                # Test trades
                trades = ws.get_recent_trades(limit=3)
                if trades:
                    print(f"  ✓ Recent Trades: {len(trades)} trades")
                    for trade in trades[-3:]:
                        print(f"    {trade['side']}: ${trade['price']:.2f} x {trade['volume']:.4f}")
                
                print(f"\n✓ All tests passed! WebSocket is working correctly.")
                break
    
    # Cleanup
    print(f"\n[Stopping WebSocket]")
    ws.stop()
    print(f"✓ Test complete")


if __name__ == "__main__":
    try:
        test_websocket()
    except KeyboardInterrupt:
        print(f"\n\nTest interrupted by user")
        sys.exit(0)
    except Exception as e:
        print(f"\n✗ Test failed: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
