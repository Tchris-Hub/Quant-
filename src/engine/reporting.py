import pandas as pd
import numpy as np

class PerformanceReporter:
    @staticmethod
    def calculate_metrics(equity_curve, trades_df, risk_free_rate=0.0):
        """
        Calculate institutional-grade metrics.
        """
        if not equity_curve or len(equity_curve) < 2:
            return {}

        returns = pd.Series(equity_curve).pct_change().dropna()
        
        # 1. Basic Stats
        total_return = (equity_curve[-1] / equity_curve[0]) - 1
        
        # 2. Sharpe Ratio (Annualized)
        # Assuming hourly data (24*365 = 8760 periods/year)
        periods_per_year = 8760 
        avg_return = returns.mean()
        std_dev = returns.std()
        
        sharpe = (avg_return - (risk_free_rate / periods_per_year)) / std_dev * np.sqrt(periods_per_year) if std_dev != 0 else 0
        
        # 3. Sortino Ratio (Downside Deviation focus)
        downside_returns = returns[returns < 0]
        downside_std = downside_returns.std()
        sortino = (avg_return - (risk_free_rate / periods_per_year)) / downside_std * np.sqrt(periods_per_year) if (not downside_returns.empty and downside_std != 0) else 0

        # 4. Max Drawdown
        equity_series = pd.Series(equity_curve)
        rolling_max = equity_series.cummax()
        drawdowns = (equity_series - rolling_max) / rolling_max
        max_drawdown = drawdowns.min()
        
        # 5. Calmar Ratio
        calmar = total_return / abs(max_drawdown) if max_drawdown != 0 else 0
        
        # 6. Value at Risk (VaR 95%)
        var_95 = np.percentile(returns, 5)
        
        # 7. Win Rate
        if not trades_df.empty and 'pnl' in trades_df.columns:
            closed_trades = trades_df[trades_df['action'] == 'sell']
            win_rate = (len(closed_trades[closed_trades['pnl'] > 0]) / len(closed_trades)) * 100 if not closed_trades.empty else 0
        else:
            win_rate = 0

        # 8. Per-Strategy Performance
        strategy_stats = {}
        if not trades_df.empty and 'strategy' in trades_df.columns:
            for strategy in trades_df['strategy'].unique():
                strat_trades = trades_df[(trades_df['strategy'] == strategy) & (trades_df['action'] == 'sell')]
                if not strat_trades.empty:
                    strat_pnl = strat_trades['pnl'].sum()
                    strat_win_rate = (len(strat_trades[strat_trades['pnl'] > 0]) / len(strat_trades)) * 100
                    strategy_stats[strategy] = {
                        "pnl": strat_pnl,
                        "win_rate": strat_win_rate,
                        "trades": len(strat_trades)
                    }

        return {
            "total_return": total_return,
            "sharpe_ratio": sharpe,
            "sortino_ratio": sortino,
            "max_drawdown": max_drawdown,
            "calmar_ratio": calmar,
            "var_95": var_95,
            "win_rate": win_rate,
            "final_equity": equity_curve[-1],
            "strategy_stats": strategy_stats,
            "rolling_sharpe": returns.rolling(window=24).apply(lambda x: (x.mean() / x.std() * np.sqrt(periods_per_year)) if x.std() != 0 else 0).iloc[-1],
            "session_stats": PerformanceReporter.calculate_session_metrics(trades_df)
        }

    @staticmethod
    def calculate_session_metrics(trades_df):
        """Break down PnL by Trading Session (Asia, London, NY)."""
        if trades_df.empty or 'timestamp' not in trades_df.columns:
            return {}

        trades_df['timestamp'] = pd.to_datetime(trades_df['timestamp'], format='mixed', utc=True)
        trades_df['hour'] = trades_df['timestamp'].dt.hour
        
        sessions = {
            'Asia (00-08 UTC)': [0, 1, 2, 3, 4, 5, 6, 7],
            'London (08-16 UTC)': [8, 9, 10, 11, 12, 13, 14, 15],
            'NY (16-24 UTC)': [16, 17, 18, 19, 20, 21, 22, 23]
        }
        
        stats = {}
        for session, hours in sessions.items():
            session_trades = trades_df[trades_df['hour'].isin(hours) & (trades_df['action'] == 'sell')]
            if not session_trades.empty:
                stats[session] = {
                    'pnl': session_trades['pnl'].sum(),
                    'trades': len(session_trades),
                    'win_rate': (len(session_trades[session_trades['pnl'] > 0]) / len(session_trades)) * 100
                }
        return stats

    @staticmethod
    def print_summary(metrics):
        print("\n" + "="*30)
        print("   BACKTEST PERFORMANCE")
        print("="*30)
        print(f"Total Return:    {metrics.get('total_return', 0)*100:.2f}%")
        print(f"Win Rate:        {metrics.get('win_rate', 0):.2f}%")
        print(f"Max Drawdown:    {metrics.get('max_drawdown', 0)*100:.2f}%")
        print(f"Sharpe Ratio:    {metrics.get('sharpe_ratio', 0):.2f}")
        print(f"Sortino Ratio:   {metrics.get('sortino_ratio', 0):.2f}")
        print(f"Calmar Ratio:    {metrics.get('calmar_ratio', 0):.2f}")
        print(f"VaR (95%):       {metrics.get('var_95', 0)*100:.2f}%")
        print(f"Rolling Sharpe:  {metrics.get('rolling_sharpe', 0):.2f}")
        print(f"Final Equity:    ${metrics.get('final_equity', 0):.2f}")
        
        if metrics.get('strategy_stats'):
            print("\n   PER-STRATEGY STATS")
            print("-" * 20)
            for strat, stats in metrics['strategy_stats'].items():
                print(f"{strat:15} | PnL: ${stats['pnl']:8.2f} | Win: {stats['win_rate']:5.1f}% | Trades: {stats['trades']}")

        if metrics.get('session_stats'):
            print("\n   SESSION ANALYSIS")
            print("-" * 20)
            for session, stats in metrics['session_stats'].items():
                print(f"{session:18} | PnL: ${stats['pnl']:8.2f} | Win: {stats['win_rate']:5.1f}% | Trades: {stats['trades']}")
        
        print("="*30 + "\n")
