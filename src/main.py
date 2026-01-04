import time
import sys
from src.config import Config
from src.data.exchange import ExchangeConnector
from src.data.websocket_connector import KrakenWebSocketConnector
from src.data.storage import DataStore
from src.engine.features import FeatureEngineer
from src.engine.execution import RiskManager, OrderExecutor
from src.llm.client import LLMClient
from src.engine.logger import TradeLogger
from src.engine.position_manager import PositionManager

def main():
    print("Starting AI Crypto Trading Bot...")
    try:
        Config.validate()
        print(f"Configuration Validated.")
        print(f"Mode: {'PAPER TRADING' if Config.PAPER_TRADING else 'LIVE TRADING'}")
        print(f"Exchange: {Config.EXCHANGE_ID}")
        print(f"Symbol: {Config.SYMBOL}")
        print(f"WebSocket: {'ENABLED' if Config.ENABLE_WEBSOCKET else 'DISABLED'}")
        
        # Initialize components
        exchange = ExchangeConnector()
        data_store = DataStore()
        feature_engineer = FeatureEngineer()
        llm_client = LLMClient()
        risk_manager = RiskManager()
        
        # New Components
        logger = TradeLogger()
        position_manager = PositionManager()
        
        # Updated Executor
        executor = OrderExecutor(exchange, logger, position_manager)
        
        # Initialize WebSocket if enabled
        ws_connector = None
        if Config.ENABLE_WEBSOCKET and Config.EXCHANGE_ID.lower() == 'kraken':
            try:
                ws_connector = KrakenWebSocketConnector()
                ws_connector.start()
                print("WebSocket connector initialized")
            except Exception as e:
                print(f"⚠ WebSocket initialization failed: {e}")
                print("Falling back to REST API polling")
                ws_connector = None
        
        print("Bot initialized successfully. Entering main loop...")
        
        while True:
            try:
                print(f"\n--- Cycle Start: {time.strftime('%Y-%m-%d %H:%M:%S')} ---")
                
                # 0. Manage Existing Positions (Trailing Stops / Exits)
                executor.manage_positions()
                
                # 1. Fetch Data (WebSocket or REST)
                use_websocket = ws_connector and ws_connector.is_connected()
                
                if use_websocket:
                    # Get data from WebSocket cache
                    df = ws_connector.get_cached_ohlcv(limit=100)
                    order_book = ws_connector.get_cached_order_book()
                    balance = exchange.fetch_balance()  # Balance still via REST
                    
                    # Display WebSocket stats
                    stats = ws_connector.get_stats()
                    print(f"[WS] Candles: {stats['candles_cached']}, "
                          f"Order Book: {stats['order_book_depth']} levels, "
                          f"Connected: {stats['connected']}")
                else:
                    # Fallback to REST API
                    print("[REST] Fetching data via REST API...")
                    df = exchange.fetch_ohlcv(limit=100)
                    order_book = exchange.fetch_order_book()
                    balance = exchange.fetch_balance()
                
                if df.empty:
                    print("No data fetched. Retrying...")
                    time.sleep(10)
                    continue

                # 2. Feature Engineering
                df = feature_engineer.add_indicators(df)
                # Save to local store
                data_store.save_candles(df, Config.SYMBOL, Config.TIMEFRAME)
                
                # Prepare Context
                context = feature_engineer.format_market_context(df, order_book, balance)
                
                # 3. AI Analysis
                print("Asking LLM for analysis...")
                signal = llm_client.get_trading_signal(context)
                
                if not signal:
                    print("No signal received from LLM.")
                    time.sleep(10)
                    continue

                print(f"Signal Received: {signal['action'].upper()} (Conf: {signal['confidence']})")
                
                # 4. Risk Check
                is_safe, message = risk_manager.check_trade_risk(signal, 1000) # TODO: Pass actual equity
                if not is_safe:
                    print(f"Risk Check Failed: {message}")
                else:
                    # 5. Execution
                    if signal['confidence'] >= 0.7: # Double check confidence threshold
                        executor.execute_order(signal)
                    else:
                        print(f"Confidence too low ({signal['confidence']}). Skipping.")

            except Exception as e:
                print(f"Cycle Error: {e}")
            
            print("Sleeping...")
            time.sleep(60) # Wait for next candle/cycle
            
    except Exception as e:
        print(f"Fatal Error: {e}")
        if ws_connector:
            ws_connector.stop()
        sys.exit(1)

if __name__ == "__main__":
    main()
