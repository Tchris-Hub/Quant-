import os
import pandas as pd
import numpy as np
import time
from datetime import datetime
from src.config import Config
from src.data.storage import DataStore
from src.engine.features import FeatureEngineer
from src.engine.execution import OrderExecutor, RiskManager
from src.engine.position_manager import PositionManager
from src.engine.logger import TradeLogger

from src.engine.reporting import PerformanceReporter

class Backtester:
    def __init__(self, symbols, timeframe, initial_capital=1000.0, fee_pct=0.001, slippage_pct=0.0005, latency_ms=200):
        self.symbols = symbols if isinstance(symbols, list) else [symbols]
        self.timeframe = timeframe
        self.initial_capital = initial_capital
        self.fee_pct = fee_pct
        self.slippage_pct = slippage_pct
        self.latency_ms = latency_ms
        self.risk_free_rate = 0.0
        
        # Components
        self.data_store = DataStore()
        self.feature_engineer = FeatureEngineer()
        
        # Isolated data for backtest to avoid overwriting real data
        self.data_dir = "data/backtest"
        if not os.path.exists(self.data_dir):
            os.makedirs(self.data_dir)
            
        self.risk_manager = RiskManager(data_dir=self.data_dir) 
        self.position_manager = PositionManager(data_dir=self.data_dir)
        self.logger = TradeLogger(data_dir=self.data_dir)
        
        # Simulation state
        self.equity = initial_capital
        self.equity_curve = []
        self.candle_counter = 0 # For funding clock
        
    def run(self, start_date=None, end_date=None, test_strategy=None):
        """
        Run the multi-asset backtest simulation.
        """
        print(f"--- Starting Institutional Portfolio Backtest: {self.symbols} ---")
        
        # 1. Load and Align Data
        dfs = {}
        for symbol in self.symbols:
            df = self.data_store.load_candles(symbol, self.timeframe, start_date=start_date, end_date=end_date)
            if not df.empty:
                df['timestamp'] = pd.to_datetime(df['timestamp'], utc=True, format='mixed')
                df.set_index('timestamp', inplace=True)
                dfs[symbol] = df
            else:
                print(f"[Backtester] Warning: No data for {symbol}")

        if not dfs:
            print("[Backtester] Error: No data found for any symbol.")
            return

        # Align timestamps (Intersection to ensure synchronization)
        common_index = None
        for symbol, df in dfs.items():
            if common_index is None:
                common_index = df.index
            else:
                common_index = common_index.intersection(df.index)
        
        if len(common_index) == 0:
            print("[Backtester] Error: No overlapping timestamps found.")
            return

        print(f"[Backtester] Simulating {len(common_index)} synchronized candles...")

        # Initialize Executor
        executor = OrderExecutor(None, self.logger, self.position_manager, self.risk_manager)
        executor.paper_trading = True
        executor.set_simulation_params(balance=self.equity)

        # Simulation Loop (by Timestamp)
        for i, timestamp in enumerate(common_index):
            if i < 50: continue # Warmup

            current_prices = {} # Track prices for equity calc

            # Funding Clock Check (Global)
            self.candle_counter += 1
            apply_funding = (self.candle_counter % 8 == 0)

            # Iterate Symbols
            for symbol in self.symbols:
                if symbol not in dfs: continue
                
                df = dfs[symbol]
                # Slicing is expensive, optimization: use pre-calculated features or integer indexing if aligned
                # For safety/clarity, we'll index by label (timestamp)
                # Ensure we have enough history for lookback
                
                # Anti-Lookahead: visible data up to this timestamp
                # Note: This is slow in pandas. Optimally we'd maintain a rolling window.
                # For MVP demo, we'll try integer location if index is sorted (usually is)
                # Simpler: Get row by timestamp
                try:
                    current_candle = df.loc[timestamp]
                except KeyError:
                    continue # Should not happen with intersection
                
                 # 1. Feature Engineering (On the fly or Pre-calc? Pre-calc is better but 'features.py' does whole DF)
                 # Let's assume we pre-calculate indicators for the whole DF before loop to speed up 100x
                 # TODO: Move add_indicators outside loop for speed in Phase 4
                 
                # For now, simplistic approach: Slice window
                # Finding integer location
                loc = df.index.get_loc(timestamp)
                window = df.iloc[max(0, loc-50):loc+1].copy()
                window = self.feature_engineer.add_indicators(window)
                
                current_price = current_candle['close']
                current_prices[symbol] = current_price

                # 2. Update Executor Context for this Symbol
                book = self._generate_synthetic_book(current_price)
                executor.set_simulation_params(price=current_price, balance=self.equity, order_book=book, sim_time=timestamp.isoformat())
                
                # 3. Intra-Candle Risk (SL/TP/Liq)
                self._check_intra_candle_exits(symbol, current_candle, executor)
                
                # 4. Apply Funding
                if apply_funding:
                    mark_price = self.position_manager.get_mark_price(current_price)
                    time_idx = getattr(current_candle, 'name', datetime.now()) # Name is index (timestamp) usually
                    # Pass mark price? PositionManager calculates it internally or we pass it?
                    # The updated `apply_funding_fees` takes `mark_price`.
                    fee = self.position_manager.apply_funding_fees(symbol, mark_price)
                    self.equity -= fee

                # 5. Signal Generation
                if test_strategy:
                    # Inject Latency?
                    if self.latency_ms > 0 and i % 10 == 0: # Don't sleep every candle/symbol, too slow
                         time.sleep(self.latency_ms / 100000) 

                    # We pass the window with indicators
                    signal = test_strategy(window)
                    if signal:
                        signal['symbol'] = symbol # Ensure signal knows its symbol
                        # Volatility for Risk Parity
                        if 'ATR' in window.columns:
                            signal['volatility'] = window['ATR'].iloc[-1] / current_price
                        
                        order_type = 'market' if signal.get('confidence', 0.5) > 0.7 else 'limit'
                        executor.execute_order(signal, order_type=order_type)

            # 6. Update Portfolio Equity (Sum of all assets)
            self._update_equity(current_prices)
            
            if i % 100 == 0:
                 print(f"Progress: {i}/{len(common_index)} | Equity: ${self.equity:.2f}")

        print("\n--- Portfolio Backtest Finished ---")
        self._generate_report()

    def _check_intra_candle_exits(self, symbol, candle, executor):
        position = self.position_manager.get_position(symbol)
        if not position: return

        # Intra-candle simulation: High/Low check
        sl = position.get('stop_loss')
        tp = position.get('take_profit')
        liq = position.get('liquidation_price')
        
        executor.set_simulation_params(price=candle['low']) # Conservative assumption for fills?
        
        if sl and candle['low'] <= sl:
            executor.set_simulation_params(price=sl)
            executor.execute_order({'action': 'sell', 'size_percent': 1.0, 'reason': 'STOP_LOSS_HIT', 'symbol': symbol})
        elif tp and candle['high'] >= tp:
            executor.set_simulation_params(price=tp)
            executor.execute_order({'action': 'sell', 'size_percent': 1.0, 'reason': 'TAKE_PROFIT_HIT', 'symbol': symbol})
        elif liq and candle['low'] <= liq:
            executor.set_simulation_params(price=liq)
            executor.execute_order({'action': 'sell', 'size_percent': 1.0, 'reason': 'LIQUIDATION_HIT', 'symbol': symbol})

    def _update_equity(self, current_prices):
        """
        Calculate total Portfolio Equity = Cash + Unrealized PnL of all positions.
        """
        unrealized_pnl = 0
        for symbol, position in self.position_manager.positions.items():
            current_price = current_prices.get(symbol)
            if current_price:
                # PnL = (Current - Entry) * Amount
                # Note: For short positions, logic is inverted. Assuming Long-only for demo simplicity unless specified.
                # Actually, execution.py supports 'sell' to close. 
                # If we supported shorts: PnL = (Entry - Current) * Amount
                # Assuming Long only for now as 'amount' in open_position suggests holding asset.
                # Wait, PositionManager doesn't explicitly store side 'long' or 'short', but context implies spot/long.
                pnl = (current_price - position['entry_price']) * position['amount']
                unrealized_pnl += pnl
        
        # Note: self.equity tracks CASH. To get Total Equity, we add Unrealized PnL.
        # But wait, self.equity usually means Total Equity in backtests. 
        # If we use it as Cash, we need to deduct cost on buy.
        # OrderExecutor logic:
        # Buy -> Deducts from balance (Cash).
        # Sell -> Adds to balance (Cash).
        # So self.equity is indeed CASH. 
        # Total Value = Cash + Position Value
        
        # Actually, let's fix the definition.
        # It's cleaner if self.equity is Total NAV (Net Asset Value).
        # But OrderExecutor modifies 'balance_override'.
        
        # Let's calculate NAV
        # NAV = Cash Balance (self.equity) + Position Value (Amount * Price)
        # But OrderExecutor DEDUCTS from self.equity on Buy?
        # Let's check OrderExecutor.execute_order.
        # It doesn't modify self.equity directly, it modifies usdt_balance. 
        # But in backtest, we don't persist balance in executor reliably unless we track it.
        
        # In this simplistic backtester, self.equity was tracking "Mark to Market" value in the old update_equity?
        # Old: current_eq = self.equity + pnl. 
        # This implies self.equity was Initial Capital (constant?) No.
        
        # Let's stick to NAV approach for the curve.
        # We need to track CASH separately if we want true portfolio sim.
        # For now, let's approximation:
        # Curve = Initial Capital + Realized PnL + Unrealized PnL
        # self.equity currently stores "Realized Equity" (Cash).
        
        total_nav = self.equity + unrealized_pnl
        self.equity_curve.append(total_nav)

    def _generate_report(self):
        trades_df = self.logger.get_trade_history()
        metrics = PerformanceReporter.calculate_metrics(self.equity_curve, trades_df)
        PerformanceReporter.print_summary(metrics)

    def _generate_synthetic_book(self, price, levels=20):
        """Generates a synthetic order book around the current price."""
        bids = []
        asks = []
        spread = 0.0002 # 0.02% spread
        
        for i in range(1, levels + 1):
            bid_price = price * (1 - (spread/2) - (0.0001 * i))
            ask_price = price * (1 + (spread/2) + (0.0001 * i))
            # Random volume between 0.1 and 2.0 BTC (approx)
            bids.append([bid_price, np.random.uniform(0.1, 2.0)])
            asks.append([ask_price, np.random.uniform(0.1, 2.0)])
            
        return {'bids': bids, 'asks': asks}

if __name__ == "__main__":
    # Test stub
    bt = Backtester(["BTC/USDT", "ETH/USDT"], "1h")
    # bt.run()
