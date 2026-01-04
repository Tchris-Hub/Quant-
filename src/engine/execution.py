import time
from src.config import Config

class RiskManager:
    def __init__(self):
        self.max_risk_per_trade = Config.RISK_PER_TRADE
        self.max_leverage = Config.MAX_LEVERAGE
        self.daily_loss_limit = 0.05 # 5% max daily loss
        self.current_daily_loss = 0.0

    def check_trade_risk(self, signal, equity):
        """
        Validate if the trade is within risk parameters.
        """
        if signal['action'] == 'hold':
            return True, "Hold signal"

        # Check size
        size_pct = signal.get('size_percent', 0)
        if size_pct > self.max_risk_per_trade * 5: # Cap max size at 5x risk unit (heuristic)
             # Allow LLM to suggest size, but cap it hard at 5% for safety if not specified
             pass
        
        if size_pct > 0.05:
            return False, f"Size {size_pct} exceeds max allowed 0.05"

        # Check daily loss (simplified)
        if self.current_daily_loss >= self.daily_loss_limit:
            return False, "Daily loss limit reached"

        return True, "Risk check passed"

class OrderExecutor:
    def __init__(self, exchange_connector, logger, position_manager):
        self.exchange = exchange_connector
        self.logger = logger
        self.position_manager = position_manager
        self.paper_trading = Config.PAPER_TRADING

    def manage_positions(self):
        """
        Check active positions for Stop Loss / Take Profit.
        """
        symbol = Config.SYMBOL
        position = self.position_manager.get_position(symbol)
        
        if not position:
            return

        current_price = self.exchange.get_current_price()
        if not current_price:
            return

        should_exit, reason = self.position_manager.check_exit_conditions(symbol, current_price)
        
        if should_exit:
            print(f"[Risk] Exit triggered for {symbol}: {reason}")
            # Create a sell signal to close the position
            exit_signal = {
                'action': 'sell',
                'size_percent': 1.0, # Close full position
                'reason': reason
            }
            self.execute_order(exit_signal)

    def execute_order(self, signal):
        """
        Execute the order based on the signal.
        """
        action = signal['action']
        symbol = Config.SYMBOL
        
        # 1. Check if we already have a position
        current_position = self.position_manager.get_position(symbol)
        
        if action == 'hold':
            print("Signal is HOLD. No action.")
            return

        if action == 'buy':
            if current_position:
                print(f"Skipping BUY: Position already open for {symbol}")
                return
        
        elif action == 'sell':
            if not current_position:
                print(f"Skipping SELL: No open position for {symbol}")
                return

        size_pct = signal.get('size_percent', 1.0)
        
        # Calculate amount
        balance = self.exchange.fetch_balance()
        if not balance:
            print("Failed to fetch balance")
            return

        usdt_balance = balance.get('USDT', {}).get('free', 0) if not self.paper_trading else Config.INITIAL_CAPITAL
        
        current_price = self.exchange.get_current_price()
        if not current_price:
            print("Failed to get price")
            return

        # Calculate trade amount
        if action == 'buy':
            amount_usdt = usdt_balance * size_pct
            amount_coin = amount_usdt / current_price
        else: # Sell
            # For sell, size_pct applies to the position amount
            amount_coin = current_position['amount'] * size_pct
            amount_usdt = amount_coin * current_price

        print(f"[{'PAPER' if self.paper_trading else 'LIVE'}] Executing {action.upper()} {symbol}")
        print(f"Size: {amount_coin:.6f} ({amount_usdt:.2f} USDT) @ {current_price}")
        print(f"Reason: {signal.get('reason')}")

        # Execute
        fill_price = current_price
        fee = 0
        
        if self.paper_trading:
            self._execute_paper(action, symbol, amount_coin, current_price)
        else:
            self._execute_live(action, symbol, amount_coin)
            # In live trading, we'd get the actual fill price and fee from the order response
            # For now, we assume fill at current price for logging simplicity
        
        # Post-Execution: Log and Update Position Manager
        if action == 'buy':
            self.position_manager.open_position(
                symbol=symbol,
                price=fill_price,
                amount=amount_coin,
                stop_loss=signal.get('stop_loss'),
                take_profit=signal.get('take_profit'),
                reason=signal.get('reason')
            )
            
            # Log Entry
            self.logger.log_trade({
                'symbol': symbol,
                'action': 'buy',
                'price': fill_price,
                'amount': amount_coin,
                'cost': amount_usdt,
                'fee': fee,
                'reason': signal.get('reason')
            })
            
        elif action == 'sell':
            # Calculate PnL
            closed_pos = self.position_manager.close_position(symbol)
            if closed_pos:
                entry_price = closed_pos['entry_price']
                pnl = (fill_price - entry_price) * amount_coin
                pnl_percent = ((fill_price - entry_price) / entry_price) * 100
                
                # Log Exit
                self.logger.log_trade({
                    'symbol': symbol,
                    'action': 'sell',
                    'price': fill_price,
                    'amount': amount_coin,
                    'cost': amount_usdt,
                    'fee': fee,
                    'pnl': pnl,
                    'pnl_percent': pnl_percent,
                    'reason': signal.get('reason')
                })

    def _execute_paper(self, action, symbol, amount, price):
        # Simulate fill
        print(f"PAPER TRADE FILLED: {action} {amount} @ {price}")

    def _execute_live(self, action, symbol, amount):
        try:
            if action == 'buy':
                order = self.exchange.exchange.create_market_buy_order(symbol, amount)
            elif action == 'sell':
                order = self.exchange.exchange.create_market_sell_order(symbol, amount)
            print(f"Order Placed: {order['id']}")
        except Exception as e:
            print(f"Execution Error: {e}")
