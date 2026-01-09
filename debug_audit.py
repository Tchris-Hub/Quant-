from src.engine.execution import AuditLogger
import os

def debug_audit():
    print("Testing AuditLogger...")
    if not os.path.exists("data/backtest"):
        os.makedirs("data/backtest")
        
    logger = AuditLogger("data/backtest")
    logger.log_decision("DEBUG_TEST", {"status": "ok"})
    
    if os.path.exists("data/backtest/audit.jsonl"):
        print("SUCCESS: audit.jsonl exists.")
        with open("data/backtest/audit.jsonl", "r") as f:
            print(f"Content: {f.read()}")
    else:
        print("FAILURE: audit.jsonl not found.")

if __name__ == "__main__":
    debug_audit()
