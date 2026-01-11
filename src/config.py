import os
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

class Config:
    # LLM Configuration (supports both Ollama and DeepSeek)
    LLM_PROVIDER = os.getenv("LLM_PROVIDER", "ollama")  # "deepseek" or "ollama"
    LLM_MODEL = os.getenv("LLM_MODEL", "gemma:2b")
    LLM_BASE_URL = os.getenv("LLM_BASE_URL", "http://localhost:11434/v1")
    LLM_API_KEY = os.getenv("LLM_API_KEY", "ollama") # Ollama doesn't require a key, but the client needs a placeholder
    
    # Legacy DeepSeek (for backwards compatibility)
    DEEPSEEK_API_KEY = os.getenv("DEEPSEEK_API_KEY")
    DEEPSEEK_BASE_URL = os.getenv("DEEPSEEK_BASE_URL", "https://api.deepseek.com/v1")

    # Exchange
    EXCHANGE_ID = os.getenv("EXCHANGE_ID", "binance")
    EXCHANGE_API_KEY = os.getenv("EXCHANGE_API_KEY")
    EXCHANGE_SECRET = os.getenv("EXCHANGE_SECRET")

    # Trading
    # Supported Symbols for Multi-Asset Loop
    SYMBOLS = os.getenv("TRADING_SYMBOLS", "BTC/USDT,ETH/USDT,SOL/USDT").split(",")
    # Legacy support for single symbol if needed, defaulting to first in list
    SYMBOL = SYMBOLS[0] 
    TIMEFRAME = os.getenv("TIMEFRAME", "1h")
    INITIAL_CAPITAL = float(os.getenv("INITIAL_CAPITAL", "1000.0"))
    RISK_PER_TRADE = float(os.getenv("RISK_PER_TRADE_PERCENT", "0.01"))
    MAX_LEVERAGE = int(os.getenv("MAX_LEVERAGE", "1"))
    MAX_TOTAL_EXPOSURE = float(os.getenv("MAX_TOTAL_EXPOSURE", "3.0")) # Max 3x leverage on portfolio
    CORRELATION_LIMIT = float(os.getenv("CORRELATION_LIMIT", "0.8")) # Max allowed correlation
    
    PAPER_TRADING = os.getenv("PAPER_TRADING", "True").lower() == "true"

    # WebSocket
    ENABLE_WEBSOCKET = os.getenv("ENABLE_WEBSOCKET", "True").lower() == "true"
    WS_RECONNECT_DELAY = os.getenv("WS_RECONNECT_DELAY", "5")
    WS_PING_INTERVAL = os.getenv("WS_PING_INTERVAL", "30")
    ORDER_BOOK_DEPTH = os.getenv("ORDER_BOOK_DEPTH", "10")

    # Alerts
    TELEGRAM_TOKEN = os.getenv("TELEGRAM_TOKEN", "")
    TELEGRAM_CHAT_ID = os.getenv("TELEGRAM_CHAT_ID", "")
    SLACK_WEBHOOK_URL = os.getenv("SLACK_WEBHOOK_URL", "")

    @classmethod
    def validate(cls):
        """Validate critical configuration."""
        if cls.LLM_PROVIDER == "deepseek" and not cls.DEEPSEEK_API_KEY:
            raise ValueError("Missing DEEPSEEK_API_KEY (required for DeepSeek provider)")
        if not cls.EXCHANGE_API_KEY or not cls.EXCHANGE_SECRET:
            raise ValueError("Missing Exchange API Credentials")
        print(f"✓ LLM Provider: {cls.LLM_PROVIDER} | Model: {cls.LLM_MODEL}")
