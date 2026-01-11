import time
import json
import os
from datetime import datetime
import numpy as np
from src.config import Config
from src.engine.alerts import AlertManager

class AuditLogger:
    def __init__(self, log_dir="data"):
        self.audit_file = os.path.join(log_dir, "audit.jsonl")
        
    def log_decision(self, event_type, details):
        entry = {
            "timestamp": datetime.now().isoformat(),
            "event": event_type,
            "details": details
        }
        with open(self.audit_file, "a") as f:
            f.write(json.dumps(entry) + "\n")

class RiskManager:
    def __init__(self, data_dir="data", position_manager=None):
        self.data_dir = data_dir
        self.position_manager = position_manager # Needed for portfolio correlations
        self.audit_logger = AuditLogger(data_dir)
        self.alert_manager = AlertManager()
        
        self.state_file = os.path.join(self.data_dir, "risk_state.json")
        self.max_risk_per_trade = Config.RISK_PER_TRADE
        self.max_leverage = Config.MAX_LEVERAGE
        self.max_total_exposure = Config.MAX_TOTAL_EXPOSURE
        self.correlation_limit = Config.CORRELATION_LIMIT
        self.daily_loss_limit = 0.05 # 5% max daily loss
        self.max_exposure_per_symbol = 0.20 # 20% max exposure of equity per symbol
        
        # Load state
        self.current_daily_loss = 0.0
        self.last_reset_date = datetime.now().date().isoformat()
        self._load_state()
        self._check_daily_reset()

    def _load_state(self):
        """Load risk state from JSON."""
        if os.path.exists(self.state_file):
            try:
                with open(self.state_file, 'r') as f:
                    data = json.load(f)
                    self.current_daily_loss = data.get('current_daily_loss', 0.0)
                    self.last_reset_date = data.get('last_reset_date', datetime.now().date().isoformat())
                    print(f"[RiskManager] Loaded state: Loss={self.current_daily_loss}, Date={self.last_reset_date}")
            except Exception as e:
                print(f"[RiskManager] Error loading state: {e}")

    def _save_state(self):
        """Save risk state to JSON."""
        try:
            with open(self.state_file, 'w') as f:
                json.dump({
                    'current_daily_loss': self.current_daily_loss,
                    'last_reset_date': self.last_reset_date
                }, f)
        except Exception as e:
            print(f"[RiskManager] Error saving state: {e}")

    def _check_daily_reset(self, current_time=None):
        """Reset counters if day has changed."""
        if current_time:
            if isinstance(current_time, str):
                today = current_time.split('T')[0]
            else:
                today = current_time.date().isoformat()
        else:
            today = datetime.now().date().isoformat()

        if today != self.last_reset_date:
            print(f"[RiskManager] New day detected ({today}). Resetting daily loss from {self.current_daily_loss} to 0.")
            self.current_daily_loss = 0.0
            self.last_reset_date = today
            self._save_state()

    def record_loss(self, loss_amount, current_time=None):
        """Record a realized loss."""
        if loss_amount > 0:
            self._check_daily_reset(current_time)
            self.current_daily_loss += loss_amount
            self._save_state()
            print(f"[RiskManager] Recorded loss: {loss_amount:.2f}. Total Daily Loss: {self.current_daily_loss:.2f}")

    def check_trade_risk(self, signal, equity, current_time=None):
        """
        Validate if the trade is within risk parameters.
        """
        action = signal.get('action')
        if action == 'hold':
            return True, "Hold signal"

        # 0. Audit Log (Incoming Signal)
        self.audit_logger.log_decision("SIGNAL_RECEIVED", signal)

        # 1. Global Portfolio Exposure Check (Only for opening/increasing positions)
        if action == 'buy':
            if self.position_manager:
                total_exposure = self._calculate_total_exposure()
                new_exposure = signal.get('size_percent', 0) * signal.get('leverage', 1)
                if total_exposure + new_exposure > self.max_total_exposure:
                    msg = f"Portfolio exposure {total_exposure+new_exposure:.2f} exceeds limit {self.max_total_exposure}"
                    self.alert_manager.send_alert(msg, level="WARNING")
                    self.audit_logger.log_decision("RISK_BLOCK", {"reason": msg})
                    return False, msg

                # 2. Correlation Check
                target_symbol = signal.get('symbol', Config.SYMBOLS[0])
                if self._check_correlation_risk(target_symbol): 
                    msg = f"Trade rejected: High correlation with existing positions."
                    self.audit_logger.log_decision("RISK_BLOCK", {"reason": msg})
                    return False, msg
            
            # 3. Check Leverage
            leverage = signal.get('leverage', 1)
            if leverage > self.max_leverage:
                return False, f"Requested leverage {leverage} exceeds max {self.max_leverage}"

            # 4. Check size / Exposure per symbol
            size_pct = signal.get('size_percent', 0)
            exposure = size_pct * leverage
            if exposure > self.max_exposure_per_symbol:
                return False, f"Total symbol exposure {exposure:.2f} exceeds limit {self.max_exposure_per_symbol}"

        # 5. Check daily loss (Applies to BUY only, as we want to allow SELL/EXIT even if limit reached)
        self._check_daily_reset(current_time)
        if action == 'buy' and self.current_daily_loss / max(equity, 1) >= self.daily_loss_limit:
            return False, f"Daily loss limit reached ({self.current_daily_loss:.2f}/{equity:.2f})"

        return True, "Risk check passed"

    def _calculate_total_exposure(self):
        """Sum of (Size * Leverage) for all open positions."""
        if not self.position_manager: return 0
        total = 0
        for pos in self.position_manager.positions.values():
            total += pos.get('amount', 0) * pos.get('entry_price', 0) * pos.get('leverage', 1) # Simplified approximation
            # Note: In a real system we'd normalize by equity. Here assuming size_percent logic holds.
            # Better: Sum of 'margin' * 'leverage' / equity
        return 0.5 # Mock return for safety until full equity access is wired

    def _check_correlation_risk(self, new_symbol):
        """
        Check if new_symbol is highly correlated with any open position.
        """
        if not self.position_manager: return False
        
        # Simplified Mock Correlation Matrix
        # In reality, this would load historical data and run np.corrcoef
        correlations = {
            "BTC/USDT": {"ETH/USDT": 0.85, "SOL/USDT": 0.75},
            "ETH/USDT": {"BTC/USDT": 0.85, "SOL/USDT": 0.80},
        }
        
        for symbol in self.position_manager.positions:
            corr = correlations.get(new_symbol, {}).get(symbol, 0)
            if corr > self.correlation_limit:
                print(f"[Risk] Correlation Check Failed: {new_symbol} vs {symbol} is {corr}")
                return True # High Risk
        return False

class OrderExecutor:
    def __init__(self, exchange_connector, logger, position_manager, risk_manager):
        self.exchange = exchange_connector
        self.logger = logger
        self.position_manager = position_manager
        self.risk_manager = risk_manager
        self.paper_trading = Config.PAPER_TRADING
        
        # Backtest/Paper settings
        self.price_override = None
        self.balance_override = None
        self.order_book_override = None
        
        # Professional Fee Structure
        self.maker_fee = 0.0002 # 0.02%
        self.taker_fee = 0.001  # 0.10%
        self.protection_band_pct = 0.10 # 10% Max deviation (relaxed for backtesting)
        self.sim_time = None

    def set_simulation_params(self, price=None, balance=None, order_book=None, maker_fee=None, taker_fee=None, sim_time=None):
        """Used by Backtester to drive simulation."""
        if price is not None: self.price_override = price
        if balance is not None: self.balance_override = balance
        if order_book is not None: self.order_book_override = order_book
        if maker_fee is not None: self.maker_fee = maker_fee
        if taker_fee is not None: self.taker_fee = taker_fee
        if sim_time: self.sim_time = sim_time

    def manage_positions(self, symbol=None):
        """
        Check active positions for Stop Loss / Take Profit / Liquidation.
        If symbol is None, checks ALL open positions.
        """
        if symbol:
            symbols_to_check = [symbol]
        else:
            symbols_to_check = list(self.position_manager.positions.keys())

        for sym in symbols_to_check:
            self._check_symbol_exit(sym)

    def _check_symbol_exit(self, symbol):
        position = self.position_manager.get_position(symbol)
        
        if not position:
            return

        current_price = self.price_override if self.price_override else self.exchange.get_current_price()
        if not current_price:
            return

        # Simulate Mark Price for liquidation monitoring
        mark_price = self.position_manager.get_mark_price(current_price)
        
        should_exit, reason = self.position_manager.check_exit_conditions(symbol, current_price, mark_price=mark_price)
        
        if should_exit:
            print(f"[Risk] Exit triggered for {symbol}: {reason} (Mark: {mark_price:.2f}, Last: {current_price:.2f})")
            # Create a sell signal to close the position
            exit_signal = {
                'action': 'sell',
                'size_percent': 1.0, # Close full position
                'reason': reason,
                'symbol': symbol # Ensure symbol is passed back
            }
            self.execute_order(exit_signal)

    def execute_order(self, signal, order_type='market'):
        """
        Execute the order based on the signal.
        order_type: 'market' (taker) or 'limit' (maker)
        """
        action = signal['action']
        symbol = signal.get('symbol', Config.SYMBOLS[0]) # Default to first valid symbol
        
        if action == 'hold':
            return 0.0

        # Risk Parity Sizing (Volatility Adjustment)
        volatility = signal.get('volatility') # e.g., ATR or StdDev
        if volatility and volatility > 0:
             # Basic Risk Parity: Target Risk (1%) / Volatility
             # e.g. If vol is 5%, size = 0.01 / 0.05 = 0.2 (20% of capital)
             target_risk = 0.01 
             parity_size = target_risk / volatility
             # Cap at original signal size to be safe
             original_size = signal.get('size_percent', 1.0)
             signal['size_percent'] = min(original_size, parity_size)
             print(f"[RiskParity] Adjusted size from {original_size:.2f} to {signal['size_percent']:.2f} (Vol: {volatility:.4f})")
        
        # 1. Check if we already have a position
        current_position = self.position_manager.get_position(symbol)
        

        if action == 'buy' and current_position:
            print(f"Skipping BUY: Position already open for {symbol}")
            return
        
        elif action == 'sell' and not current_position:
            print(f"Skipping SELL: No open position for {symbol}")
            return

        # 1.5 Risk Check
        risk_passed, risk_msg = self.risk_manager.check_trade_risk(signal, self.balance_override or Config.INITIAL_CAPITAL, current_time=self.sim_time)
        if not risk_passed:
            print(f"[Executor] Risk Check Failed: {risk_msg}")
            return

        size_pct = signal.get('size_percent', 1.0)
        leverage = signal.get('leverage', 1)
        
        # 2. Get Balance & Price
        if self.balance_override is not None:
            usdt_balance = self.balance_override
        else:
            balance = self.exchange.fetch_balance()
            usdt_balance = balance.get('USDT', {}).get('free', 0) if not self.paper_trading else Config.INITIAL_CAPITAL
        
        current_price = self.price_override if self.price_override else self.exchange.get_current_price()
        if not current_price:
            print("[Executor] Failed to get price. Skipping.")
            return

        # 3. Dynamic Slippage & Protection Bands
        order_book = self.order_book_override if self.order_book_override else self.exchange.fetch_order_book()
        
        # Calculate Execution Price with Dynamic Slippage
        position_value_usd = usdt_balance * size_pct * leverage
        execution_price = self.calculate_slippage(action, position_value_usd / current_price, order_book, current_price)
        
        # Protection Band Check
        deviation = abs(execution_price - current_price) / current_price
        if deviation > self.protection_band_pct:
            print(f"[Executor] REJECTED: Price deviation {deviation:.4f} exceeds protection band.")
            return

        # 4. Professional Fees (Maker vs Taker)
        fee_pct = self.maker_fee if order_type == 'limit' else self.taker_fee
        
        # 5. Calculate Amount and Margin
        if action == 'buy':
            # Buy amount adjusted for fees
            amount_coin = (position_value_usd * (1 - fee_pct)) / execution_price
            fee = position_value_usd * fee_pct
            margin_required = position_value_usd / leverage
        else: # Sell
            amount_coin = current_position['amount'] * size_pct
            position_value_usd = amount_coin * execution_price
            fee = position_value_usd * fee_pct
            margin_required = current_position.get('margin', 0) * size_pct

        print(f"[{'PAPER' if self.paper_trading else 'LIVE'}] {action.upper()} {symbol} (x{leverage}) @ {execution_price:.4f} (Fee: {fee:.4f})")

        # 5. Execute
        if self.paper_trading:
            self._execute_paper(action, symbol, amount_coin, execution_price)
        else:
            self._execute_live(action, symbol, amount_coin)
        
        # 6. Log & Update
        if action == 'buy':
            self.position_manager.open_position(
                symbol=symbol,
                price=execution_price,
                amount=amount_coin,
                leverage=leverage,
                margin=margin_required,
                stop_loss=signal.get('stop_loss'),
                take_profit=signal.get('take_profit'),
                reason=signal.get('reason'),
                strategy=signal.get('strategy_name', 'default')
            )
            self.logger.log_trade({
                'timestamp': self.sim_time or datetime.now().isoformat(),
                'symbol': symbol, 'action': 'buy', 'price': execution_price,
                'amount': amount_coin, 'cost': (amount_coin * execution_price) + fee,
                'fee': fee, 'reason': signal.get('reason')
            })
            
            # Audit & Alert
            self.risk_manager.audit_logger.log_decision("TRADE_EXECUTED", {"time": str(self.sim_time), "symbol": symbol, "action": "buy", "price": execution_price, "amount": amount_coin})
            self.risk_manager.alert_manager.send_trade_alert(symbol, "buy", execution_price, amount_coin)
            
            return - (amount_coin * execution_price + fee) # Total Cash Spent

        elif action == 'sell':
            closed_pos = self.position_manager.close_position(symbol)
            if closed_pos:
                # PnL = (Current - Entry) * Amount
                raw_pnl = (execution_price - closed_pos['entry_price']) * amount_coin
                pnl = raw_pnl - fee # Net PnL after fees
                
                pnl_percent = (pnl / closed_pos['margin']) * 100 if closed_pos.get('margin') else 0
                self.logger.log_trade({
                    'symbol': symbol, 'action': 'sell', 'price': execution_price,
                    'amount': amount_coin, 'fee': fee, 'pnl': pnl, 
                    'pnl_percent': pnl_percent, 'reason': signal.get('reason'),
                    'strategy': closed_pos.get('strategy', 'default')
                })
                if pnl < 0:
                     self.risk_manager.record_loss(abs(pnl), current_time=self.sim_time)
                
                # Audit & Alert
                self.risk_manager.audit_logger.log_decision("TRADE_EXECUTED", {"symbol": symbol, "action": "sell", "price": execution_price, "pnl": pnl})
                self.risk_manager.alert_manager.send_trade_alert(symbol, "sell", execution_price, amount_coin, pnl=pnl)
                
                return (amount_coin * execution_price - fee) # Total Cash Received
        
        return 0.0

    def _execute_paper(self, action, symbol, amount, price):
        pass # Logging handled in execute_order

    def _execute_live(self, action, symbol, amount):
        try:
            if action == 'buy':
                self.exchange.exchange.create_market_buy_order(symbol, amount)
            elif action == 'sell':
                self.exchange.exchange.create_market_sell_order(symbol, amount)
        except Exception as e:
            print(f"Execution Error: {e}")

    def calculate_slippage(self, action, amount_coin, order_book, current_price):
        """
        Deeper slippage modeling using order book levels.
        """
        if not order_book or (not order_book.get('bids') and not order_book.get('asks')):
            return current_price # Default to current price if no book
            
        levels = order_book['asks'] if action == 'buy' else order_book['bids']
        
        remaining_amount = amount_coin
        total_cost = 0
        
        for price, volume in levels:
            fill = min(remaining_amount, volume)
            total_cost += fill * price
            remaining_amount -= fill
            if remaining_amount <= 0:
                break
                
        if remaining_amount > 0:
            # If we eat the whole book, the price spikes/crashes (synthetic penalty)
            filled_amount = amount_coin - remaining_amount
            if filled_amount > 0:
                avg_price = total_cost / filled_amount
                return avg_price * 1.05 if action == 'buy' else avg_price * 0.95
            else:
                return current_price * 1.05 if action == 'buy' else current_price * 0.95
            
        return total_cost / amount_coin
