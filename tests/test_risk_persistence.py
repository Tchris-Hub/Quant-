import os
import shutil
import json
from datetime import datetime, timedelta
from src.engine.execution import RiskManager
from src.config import Config

TEST_DATA_DIR = "tests/test_data"

def setup():
    if os.path.exists(TEST_DATA_DIR):
        shutil.rmtree(TEST_DATA_DIR)
    os.makedirs(TEST_DATA_DIR)

def test_persistence():
    print("Test 1: Persistence across restarts...")
    # 1. Start fresh
    rm1 = RiskManager(data_dir=TEST_DATA_DIR)
    assert rm1.current_daily_loss == 0.0, "Initial loss should be 0"
    
    # 2. Record loss
    rm1.record_loss(50.0)
    assert rm1.current_daily_loss == 50.0, "Loss should be 50"
    
    # 3. Restart (New Instance)
    rm2 = RiskManager(data_dir=TEST_DATA_DIR)
    assert rm2.current_daily_loss == 50.0, f"Restored loss should be 50, got {rm2.current_daily_loss}"
    print("PASS")

def test_daily_reset():
    print("Test 2: Daily Reset...")
    # 1. Setup existing state with yesterday's date
    yesterday = (datetime.now() - timedelta(days=1)).date().isoformat()
    state = {
        'current_daily_loss': 100.0,
        'last_reset_date': yesterday
    }
    with open(os.path.join(TEST_DATA_DIR, "risk_state.json"), 'w') as f:
        json.dump(state, f)
        
    # 2. Init RiskManager (should detect date change and reset)
    rm = RiskManager(data_dir=TEST_DATA_DIR)
    assert rm.current_daily_loss == 0.0, f"Loss should reset to 0, got {rm.current_daily_loss}"
    assert rm.last_reset_date == datetime.now().date().isoformat(), "Date should update to today"
    print("PASS")

if __name__ == "__main__":
    try:
        setup()
        test_persistence()
        test_daily_reset()
        print("\nALL TESTS PASSED")
    except Exception as e:
        print(f"\nTEST FAILED: {e}")
    finally:
        if os.path.exists(TEST_DATA_DIR):
            shutil.rmtree(TEST_DATA_DIR)
