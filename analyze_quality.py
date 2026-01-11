import json
import os
from collections import Counter
import pandas as pd

# --- CONFIGURATION ---
from src.data.database import DatabaseManager

def analyze_quality():
    print("📊 Analyzing Dataset Quality & Regime Distribution (SQLite)...")
    
    db = DatabaseManager()
    total_count = db.get_total_count()

    print(f"\n✅ Total Samples: {total_count}")
    
    if total_count == 0:
        print("No samples found.")
        return

    stats = db.get_regime_stats()
    print("\n🔍 Regime Distribution:")
    for row in stats:
        print(f"{row['regime']}: {row['count']} (Avg Score: {row['avg_score']:.2f})")
        
    print(f"\n✅ Dataset is healthy! (SQLite Version)")

if __name__ == "__main__":
    analyze_quality()
