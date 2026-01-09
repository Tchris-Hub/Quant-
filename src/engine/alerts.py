import requests
import json
from datetime import datetime
from src.config import Config

class AlertManager:
    def __init__(self):
        self.telegram_token = Config.TELEGRAM_TOKEN
        self.telegram_chat_id = Config.TELEGRAM_CHAT_ID
        self.slack_webhook_url = Config.SLACK_WEBHOOK_URL
        self.enabled = bool(self.telegram_token and self.telegram_chat_id) or bool(self.slack_webhook_url)

    def send_alert(self, message, level="INFO"):
        """
        Send an alert to configured channels.
        Level: INFO, WARNING, ERROR, SUCCESS
        """
        if not self.enabled:
            return

        timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        formatted_message = f"[{level}] {timestamp} | {message}"
        
        # 1. Send to Telegram
        if self.telegram_token and self.telegram_chat_id:
            try:
                url = f"https://api.telegram.org/bot{self.telegram_token}/sendMessage"
                payload = {
                    "chat_id": self.telegram_chat_id,
                    "text": formatted_message,
                    "parse_mode": "Markdown"
                }
                requests.post(url, json=payload, timeout=5)
            except Exception as e:
                print(f"[AlertManager] Telegram send failed: {e}")

        # 2. Send to Slack
        if self.slack_webhook_url:
            try:
                payload = {"text": formatted_message}
                if level == "ERROR":
                    payload['text'] = f"🚨 {formatted_message}"
                elif level == "SUCCESS":
                    payload['text'] = f"✅ {formatted_message}"
                
                requests.post(self.slack_webhook_url, json=payload, timeout=5)
            except Exception as e:
                print(f"[AlertManager] Slack send failed: {e}")

    def send_trade_alert(self, symbol, action, price, amount, pnl=None):
        """Special formatting for trade alerts."""
        icon = "🟢" if action == "buy" else "🔴"
        msg = f"{icon} **{action.upper()} {symbol}**\n"
        msg += f"Price: ${price:.4f}\n"
        msg += f"Amount: {amount:.4f}"
        
        if pnl is not None:
            pnl_icon = "💰" if pnl > 0 else "🔻"
            msg += f"\nPnL: {pnl_icon} ${pnl:.2f}"
            
        self.send_alert(msg, level="TRADE")
