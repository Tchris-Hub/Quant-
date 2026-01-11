import pandas as pd
from typing import Dict, Any, Optional

class OutcomeLabeler:
    """
    Analyzes future price data to verify if a trading decision was correct.
    Used to label training data with 'Ground Truth' outcomes.
    """
    def __init__(self, forward_window_h: int = 24):
        self.forward_window_h = forward_window_h

    def label_decision(self, decision: Dict[str, Any], df: pd.DataFrame, current_timestamp: str) -> Dict[str, Any]:
        """
        Looks forward in df from current_timestamp to calculate PnL.
        """
        action = decision.get("action", "HOLD").upper()
        if action == "HOLD":
            return {"pnl_1h": 0.0, "pnl_4h": 0.0, "is_success": True}

        try:
            # Shift timestamp to ensure we are looking forward
            ts = pd.to_datetime(current_timestamp)
            future_df = df[df.index > ts].head(self.forward_window_h)
            
            if future_df.empty:
                return {}

            entry_price = decision.get("price") or df.loc[ts, "close"]
            sl = decision.get("stop_loss_price")
            tp = decision.get("take_profit_price")
            side = decision.get("side", "LONG").upper()

            # PnL Snapshots
            pnl_1h = self._calc_pnl(future_df.iloc[:1], entry_price, side)
            pnl_4h = self._calc_pnl(future_df.iloc[:4], entry_price, side)

            # 3. Hit Tracking (Did we hit TP before SL?)
            is_success = False
            hit_sl = False
            max_drawdown = 0.0
            
            for _, candle in future_df.iterrows():
                # Track worst case during the window
                if side == "LONG":
                    drawdown = (candle["low"] - entry_price) / entry_price
                    max_drawdown = min(max_drawdown, drawdown)
                    if sl and candle["low"] <= sl:
                        hit_sl = True
                        break
                    if tp and candle["high"] >= tp:
                        is_success = True
                        break
                else: # SHORT
                    drawdown = (entry_price - candle["high"]) / entry_price
                    max_drawdown = min(max_drawdown, drawdown)
                    if sl and candle["high"] >= sl:
                        hit_sl = True
                        break
                    if tp and candle["low"] <= tp:
                        is_success = True
                        break

            # 4. Calculation of Scientific Score (-1.0 to 1.0)
            # 1.0 = Clean win (hit TP without significant drawdown)
            # -1.0 = Clean loss (hit SL or high drawdown)
            score = 0.0
            if is_success:
                score = 1.0 + max_drawdown # Punish wins that almost hit SL
            elif hit_sl:
                score = -1.0
            else:
                score = pnl_4h * 5 # Scale small movements

            return {
                "pnl_1h": round(pnl_1h, 4),
                "pnl_4h": round(pnl_4h, 4),
                "max_drawdown": round(max_drawdown, 4),
                "is_success": is_success,
                "hit_stop_loss": hit_sl,
                "score": round(max(-1.0, min(1.0, score)), 2)
            }

        except Exception as e:
            print(f"Error labeling decision: {e}")
            return {}

    def _calc_pnl(self, df: pd.DataFrame, entry: float, side: str) -> float:
        if df.empty: return 0.0
        exit_price = df.iloc[-1]["close"]
        if side == "LONG":
            return (exit_price - entry) / entry
        return (entry - exit_price) / entry

    def _calc_max_profit(self, df: pd.DataFrame, entry: float, side: str) -> float:
        if df.empty: return 0.0
        if side == "LONG":
            max_price = df["high"].max()
            return (max_price - entry) / entry
        else:
            min_price = df["low"].min()
            return (entry - min_price) / entry
