import json
import numpy as np
import os
from typing import List, Dict, Any
from sentence_transformers import SentenceTransformer

class StrategyRetriever:
    """
    Semantic Retriever that matches market conditions to strategies from the Codex.
    Uses 'all-MiniLM-L6-v2' for local, fast embeddings.
    """
    def __init__(self, codex_path: str):
        try:
            from sentence_transformers import SentenceTransformer
            self.model = SentenceTransformer('all-MiniLM-L6-v2')
        except ImportError:
            print("⚠️ sentence-transformers not installed. Vector search will be disabled.")
            self.model = None
            
        self.strategies = self._load_codex(codex_path)
        self.strategy_embeddings = self._index_strategies()

    def _load_codex(self, path: str) -> List[Dict[str, Any]]:
        if not os.path.exists(path):
            raise FileNotFoundError(f"Strategy Codex not found at {path}")
        with open(path, 'r') as f:
            return json.load(f)

    def _index_strategies(self):
        """
        Index strategies by their 'logic_description' and 'regime_tags'.
        """
        texts = []
        for s in self.strategies:
            text = f"Strategy: {s['name']} | Regimes: {', '.join(s['regime_tags'])} | Logic: {s['logic_description']}"
            texts.append(text)
        
        try:
            return self.model.encode(texts, convert_to_tensor=True)
        except Exception as e:
            print(f"⚠️ Vector indexing failed: {e}. Falling back to Keyword Matching.")
            return None

    def retrieve_top_k(self, market_regime: str, k: int = 3) -> List[Dict[str, Any]]:
        """
        Finds the top k strategies based on a market regime string.
        Falls back to keyword matching if vector search is unavailable.
        """
        if self.strategy_embeddings is not None:
            try:
                # Encode current market state
                query_embedding = self.model.encode([market_regime], convert_to_tensor=True)
                
                # Compute cosine similarity
                from sentence_transformers import util
                hits = util.semantic_search(query_embedding, self.strategy_embeddings, top_k=k)
                
                top_indices = [hit['corpus_id'] for hit in hits[0]]
                return [self.strategies[i] for i in top_indices]
            except Exception as e:
                print(f"⚠️ Vector search failed: {e}. Using Keyword Fallback.")

        # --- Keyword Fallback ---
        results = []
        regime_parts = market_regime.lower().split("|")
        for s in self.strategies:
            score = 0
            for part in regime_parts:
                for tag in s['regime_tags']:
                    if tag.lower() in part:
                        score += 1
            results.append((score, s))
        
        # Sort by score and take top k
        results.sort(key=lambda x: x[0], reverse=True)
        return [item[1] for item in results[:k]]

    def get_all_strategies(self) -> List[Dict[str, Any]]:
        return self.strategies
