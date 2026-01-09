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
        print(f"Exchange: {Config.EXCHANGE_ID}")
        print(f"Symbols: {Config.SYMBOLS}")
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
        executor = OrderExecutor(exchange, logger, position_manager, risk_manager)
        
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
        
        print("Bot initialized successfully. Entering main loop...")
        
        while True:
            try:
                current_time = time.strftime('%Y-%m-%d %H:%M:%S')
                print(f"\n--- Cycle Start: {current_time} ---")
                
                # HEARTBEAT CHECK
                if Config.ENABLE_WEBSOCKET and ws_connector and not ws_connector.is_connected():
                    msg = "❌ WebSocket Disconnected! Failing over to REST."
                    print(msg)
                    risk_manager.alert_manager.send_alert(msg, level="ERROR")
                    # Optionally try restart? ws_connector.start()

                # 0. Portfolio Management (Trailing Stops / Exits for ALL symbols)
                executor.manage_positions()

                # 1. Iterate Symbols
                for symbol in Config.SYMBOLS:
                    try:
                        print(f"\n>>> Processing {symbol}...")
                        
                        # 2. Fetch Data
                        use_websocket = ws_connector and ws_connector.is_connected()
                        # TODO: WebSocket connector currently might handle single symbol. 
                        # Assuming for now REST fallback for simplicity or multi-sub support.
                        # For Phase 3 Ops: Prioritize REST loop stability for multi-asset.
                        
                        if use_websocket and symbol == Config.SYMBOLS[0]: # Limit WS to first symbol for now if WS not updated
                            df = ws_connector.get_cached_ohlcv(limit=100)
                            order_book = ws_connector.get_cached_order_book()
                            balance = exchange.fetch_balance()
                        else:
                            # REST Fallback
                            df = exchange.fetch_ohlcv(symbol, limit=100)
                            order_book = exchange.fetch_order_book(symbol)
                            balance = exchange.fetch_balance() # Cache this?

                        if df.empty:
                            print(f"[Warn] No data for {symbol}.")
                            continue

                        # 3. Features & Analysis
                        df = feature_engineer.add_indicators(df)
                        data_store.save_candles(df, symbol, Config.TIMEFRAME)
                        
                        context = feature_engineer.format_market_context(df, order_book, balance)
                        
                        # 4. AI Signal
                        signal = llm_client.get_trading_signal(context)
                        if not signal:
                            print("No signal generated.")
                            continue
                            
                        signal['symbol'] = symbol # Inject symbol
                        print(f"Signal for {symbol}: {signal['action'].upper()} (Conf: {signal['confidence']})")
                        
                        # 5. Risk & Execution
                        # Pass TOTAL Equity approximation
                        total_equity = balance.get('USDT', {}).get('total', 1000)
                        
                        is_safe, message = risk_manager.check_trade_risk(signal, total_equity)
                        if not is_safe:
                            print(f"Risk Block: {message}")
                        elif signal['confidence'] >= 0.7:
                             executor.execute_order(signal)
                        else:
                             print(f"Skipping: Low Confidence.")
                             
                    except Exception as e:
                        print(f"Error processing {symbol}: {e}")
                        risk_manager.alert_manager.send_alert(f"Error processing {symbol}: {e}", level="ERROR")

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
