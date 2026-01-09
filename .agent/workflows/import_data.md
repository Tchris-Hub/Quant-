---
description: Import Historical Data from CryptoDataDownload
---

1. Find the URL of the CSV you want from https://www.cryptodatadownload.com/data/
   (Example: https://www.cryptodatadownload.com/cdd/Binance_BTCUSDT_1h.csv)

2. Run the importer script:
   Command: python src/utils/import_cryptodata.py [URL] [SYMBOL] [TIMEFRAME]

   Example:
   python src/utils/import_cryptodata.py https://www.cryptodatadownload.com/cdd/Binance_BTCUSDT_1h.csv BTC/USDT 1h

3. Verify the data is loaded:
   Check the `data/` folder for the new CSV.

4. Run your backtest:
   python src/main.py
