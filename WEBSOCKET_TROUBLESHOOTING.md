# WebSocket Connection Issues - Troubleshooting Guide

## Issue

WebSocket connections to Kraken are timing out:
```
✗ Timeout connecting to Kraken WebSocket v2
✗ Timeout connecting to Kraken WebSocket v1  
✗ Timeout connecting to Kraken Auth WebSocket
```

## Root Cause

This is a **network-level issue**, not a code problem. All three Kraken WebSocket endpoints are unreachable, which indicates:

1. **Firewall blocking WebSocket connections** (most likely)
2. **Corporate/School network restrictions**
3. **VPN or proxy interference**
4. **Antivirus software blocking connections**
5. **ISP restrictions** (less common)

## Solutions

### Option 1: Fix Network Issues (Recommended)

#### Check Firewall
**Windows Firewall**:
1. Open Windows Defender Firewall
2. Click "Allow an app through firewall"
3. Add Python to allowed apps for both Private and Public networks

#### Check Antivirus
- Temporarily disable antivirus to test
- If it works, add Python/WebSocket to whitelist

#### Check VPN/Proxy
- Disable VPN temporarily
- Check if you're behind a corporate proxy
- Try from a different network (mobile hotspot)

#### Test with curl
```bash
curl -i -N -H "Connection: Upgrade" -H "Upgrade: websocket" -H "Sec-WebSocket-Version: 13" -H "Sec-WebSocket-Key: test" https://ws.kraken.com/v2
```

---

### Option 2: Use REST API Only (Works Now)

The bot **already has automatic fallback** to REST API when WebSocket fails. Simply disable WebSocket:

**In `.env`**:
```bash
ENABLE_WEBSOCKET=False
```

**Then run**:
```bash
python -m src.main
```

The bot will work perfectly with REST API polling - you just won't get real-time streaming data.

---

### Option 3: Use Alternative Exchange

If you can't fix the network issue, consider using an exchange with better connectivity:

**Binance** (usually works everywhere):
```bash
EXCHANGE_ID=binance
TRADING_SYMBOL=BTC/USDT
ENABLE_WEBSOCKET=False  # Use REST for now
```

---

## Testing Network Connectivity

### Test 1: Basic Internet
```bash
ping google.com
```

### Test 2: HTTPS to Kraken
```bash
curl https://api.kraken.com/0/public/Time
```
Should return: `{"error":[],"result":{"unixtime":...}}`

### Test 3: WebSocket (requires wscat)
```bash
npm install -g wscat
wscat -c wss://ws.kraken.com/v2
```

---

## Current Status

✅ **REST API**: Working (use this for now)  
❌ **WebSocket**: Blocked by network  
✅ **Bot**: Will work with `ENABLE_WEBSOCKET=False`

## Recommendation

**For immediate use**: Disable WebSocket and use REST API polling
```bash
# In .env
ENABLE_WEBSOCKET=False
```

**For production**: Fix network issues to enable real-time WebSocket streaming
