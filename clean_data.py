import pandas as pd
import os

DATA_DIR = "data"

def clean_duplicates():
    files = [f for f in os.listdir(DATA_DIR) if f.endswith(".csv")]
    
    for filename in files:
        path = os.path.join(DATA_DIR, filename)
        print(f"🧹 Checking {filename}...")
        
        try:
            df = pd.read_csv(path)
            if 'timestamp' not in df.columns:
                print(f"Skipping {filename} (no timestamp)")
                continue
                
            original_len = len(df)
            df.drop_duplicates(subset=['timestamp'], keep='first', inplace=True)
            new_len = len(df)
            
            if new_len < original_len:
                print(f"🚨 Found {original_len - new_len} duplicates in {filename}. Removed.")
                df.to_csv(path, index=False)
            else:
                print(f"✅ {filename} is clean.")
                
        except Exception as e:
            print(f"Error reading {filename}: {e}")

if __name__ == "__main__":
    clean_duplicates()
