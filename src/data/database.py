import sqlite3
import json
import os
from typing import List, Dict, Any, Optional

# --- CONFIGURATION ---
DB_PATH = "data/brain.db"

class DatabaseManager:
    """
    Manages the 'Brain' of the bot using SQLite.
    Stores harvested samples, training data, and eventually trading history.
    """
    def __init__(self, db_path: str = DB_PATH):
        self.db_path = db_path
        self._init_db()

    def _get_connection(self):
        return sqlite3.connect(self.db_path)

    def _init_db(self):
        """Initialize the database schema."""
        if not os.path.exists("data"):
            os.makedirs("data")

        with self._get_connection() as conn:
            cursor = conn.cursor()
            
            # Table: harvested_samples
            # Stores the raw 'experience' of the bot (decisions + outcomes)
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS harvested_samples (
                    id TEXT PRIMARY KEY,
                    timestamp TEXT,
                    asset TEXT,
                    regime TEXT,
                    strategy_id TEXT,
                    score REAL,
                    pnl_4h REAL,
                    is_success INTEGER,
                    input_context TEXT,
                    llm_output TEXT,
                    outcome_json TEXT,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            """)
            
            # Index for fast regime querying
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_regime ON harvested_samples (regime)")
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_score ON harvested_samples (score)")
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_asset ON harvested_samples (asset)")
            
            conn.commit()

    def insert_sample(self, sample: Dict[str, Any]):
        """
        Insert a single harvested sample into the DB.
        expects sample dict to match the structure from the harvester.
        """
        with self._get_connection() as conn:
            cursor = conn.cursor()
            
            # Extract fields for structured columns
            outcome = sample.get("outcome", {})
            decision = json.loads(sample.get("output", "{}"))
            
            # Extract regime from input text (parsing the prompt)
            input_text = sample.get("input") or ""
            regime = "UNKNOWN"
            if "Market Regime:" in input_text:
                try:
                    regime = input_text.split("Market Regime:")[1].split("\n")[0].strip()
                except:
                    pass

            cursor.execute("""
                INSERT INTO harvested_samples (
                    id, timestamp, asset, regime, strategy_id, 
                    score, pnl_4h, is_success, 
                    input_context, llm_output, outcome_json
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                sample.get("request_id", str(decision.get("request_id", ""))), # ID
                sample.get("timestamp"),
                sample.get("asset"),
                regime,
                decision.get("strategy_id_used", "none"),
                outcome.get("score", 0.0),
                outcome.get("pnl_4h", 0.0),
                1 if outcome.get("is_success") else 0,
                sample.get("input"),
                sample.get("output"),
                json.dumps(outcome)
            ))
            conn.commit()

    def get_regime_stats(self) -> List[Dict[str, Any]]:
        """Return statistics on samples per regime."""
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                SELECT regime, count(*) as count, avg(score) as avg_score
                FROM harvested_samples
                GROUP BY regime
                ORDER BY count DESC
            """)
            return [dict(zip([column[0] for column in cursor.description], row)) for row in cursor.fetchall()]

    def get_training_data(self, min_score: float = 0.5, max_score: float = -0.5, limit: int = 2000) -> List[Dict[str, Any]]:
        """
        Fetch samples for DPO training.
        Returns a list of dicts compatible with the DPO curator.
        """
        with self._get_connection() as conn:
            conn.row_factory = sqlite3.Row
            cursor = conn.cursor()
            
            # Get winners
            cursor.execute("""
                SELECT * FROM harvested_samples 
                WHERE score >= ? OR score <= ?
                ORDER BY RANDOM() LIMIT ?
            """, (min_score, max_score, limit))
            
            results = []
            for row in cursor.fetchall():
                # Reconstruct format needed for DPO
                results.append({
                    "timestamp": row['timestamp'],
                    "asset": row['asset'],
                    "instruction": "Analyze the provided market context and strategy codex. Select the most appropriate strategy and provide a detailed trading decision in JSON format.",
                    "input": row['input_context'],
                    "output": row['llm_output'],
                    "outcome": json.loads(row['outcome_json'])
                })
            return results

    def get_total_count(self) -> int:
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT count(*) FROM harvested_samples")
            return cursor.fetchone()[0]

if __name__ == "__main__":
    db = DatabaseManager()
    print(f"✅ Database initialized at {DB_PATH}")
