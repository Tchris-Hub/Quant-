"""
Simple WebSocket connectivity test for Kraken.
Tests basic connection without any dependencies.
"""
import asyncio
import websockets
import json


async def test_kraken_ws():
    """Test basic WebSocket connection to Kraken."""
    
    # Try both v2 and v1 endpoints
    endpoints = [
        ("Kraken WebSocket v2", "wss://ws.kraken.com/v2"),
        ("Kraken WebSocket v1", "wss://ws.kraken.com"),
        ("Kraken Auth WebSocket", "wss://ws-auth.kraken.com")
    ]
    
    for name, url in endpoints:
        print(f"\n{'='*60}")
        print(f"Testing: {name}")
        print(f"URL: {url}")
        print(f"{'='*60}")
        
        try:
            print(f"Connecting...")
            async with websockets.connect(url, ping_interval=20, ping_timeout=10) as ws:
                print(f"✓ Connected successfully!")
                
                # Try to subscribe to ticker
                if "v2" in url:
                    # v2 format
                    subscription = {
                        "method": "subscribe",
                        "params": {
                            "channel": "ticker",
                            "symbol": ["BTC/USD"]
                        }
                    }
                else:
                    # v1 format
                    subscription = {
                        "event": "subscribe",
                        "pair": ["XBT/USD"],
                        "subscription": {"name": "ticker"}
                    }
                
                print(f"Sending subscription: {subscription}")
                await ws.send(json.dumps(subscription))
                
                # Wait for response
                print(f"Waiting for response...")
                response = await asyncio.wait_for(ws.recv(), timeout=10)
                print(f"✓ Received: {response[:200]}...")
                
                print(f"\n✓✓✓ {name} is working! ✓✓✓")
                return url  # Return working URL
                
        except asyncio.TimeoutError:
            print(f"✗ Timeout connecting to {name}")
        except websockets.exceptions.InvalidStatusCode as e:
            print(f"✗ Invalid status code: {e}")
        except Exception as e:
            print(f"✗ Error: {type(e).__name__}: {e}")
    
    print(f"\n✗ All endpoints failed")
    return None


if __name__ == "__main__":
    print("Kraken WebSocket Connectivity Test")
    print("This will test different Kraken WebSocket endpoints\n")
    
    working_url = asyncio.run(test_kraken_ws())
    
    if working_url:
        print(f"\n{'='*60}")
        print(f"SUCCESS! Use this URL: {working_url}")
        print(f"{'='*60}")
    else:
        print(f"\n{'='*60}")
        print(f"FAILED: Could not connect to any Kraken WebSocket endpoint")
        print(f"Possible issues:")
        print(f"  - Firewall blocking WebSocket connections")
        print(f"  - Network proxy/VPN interference")
        print(f"  - Kraken API temporarily unavailable")
        print(f"{'='*60}")
