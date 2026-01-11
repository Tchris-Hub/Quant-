# 📊 Backtest Observation Log

This file tracks the performance of the **Expert Trading LLM** compared to the baseline. Use this to determine if the "Intelligence Layer" (RAG + Regime Engine) is providing a real edge.

## 📝 Performance Summary Table

| Test Date | Model | Strategy | PnL (%) | Max Drawdown | Sharpe Ratio | Win Rate | Observations |
|-----------|-------|----------|---------|--------------|--------------|----------|--------------|
| 2026-01-11 | phi3.5 | Expert_System (v1) | - | - | - | - | Initial Run with Phi-3.5 |

---

## 🔍 Detailed Observations

### Test 1: Expert System (v1) vs Baseline
**Date:** 2026-01-10
**Configuration:** `gemma:2b` + `Strategy Codex`

- **Regime Accuracy:** Did the Regime Engine correctly identify Trending vs Ranging?
- **Logic Alignment:** Did Ollama pick the correct strategy from the Codex?
- **Validation Failures:** How many trades were rejected by the Pydantic schema?
- **Performance Lift:** (Increase/Decrease) % vs the hard-coded baseline.

---

## 📈 Fine-Tuning Readiness Tracker
*We need ~1,000 high-quality logged decisions before we can perform a real "Parameter Fine-Tuning" of the model.*

- [ ] 100 Logged Trades
- [ ] 500 Logged Trades
- [ ] 1,000 Logged Trades (Ready for Model Training)
