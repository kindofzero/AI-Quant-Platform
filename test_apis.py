import sys
import time

sys.stdout.reconfigure(encoding='utf-8')
from litellm import completion

models = [
    ("qwen3-coder:480b-cloud", "Qwen3-Coder 480B Cloud"),
    ("deepseek-v3.1:671b-cloud", "DeepSeek V3.1 671B Cloud"),
    ("gpt-oss:120b-cloud", "GPT-OSS 120B Cloud"),
    ("glm-4.6:cloud", "GLM 4.6 Cloud"),
]

prompt = """You are a trading bot code analyst. Analyze this code and suggest 2 new mathematical feature transformations:

class DataManager:
    def add_technical_indicators(self, df):
        df['sma_20'] = df['close'].rolling(20).mean()
        df['ema_50'] = df['close'].ewm(span=50).mean()
        df['rsi_14'] = self.calculate_rsi(df['close'], 14)
        df['atr_14'] = self.calculate_atr(df, 14)
        df['macd'] = df['close'].ewm(span=12).mean() - df['close'].ewm(span=26).mean()
        return df

Reply with a short bullet list, max 100 words."""

print("=" * 60)
print("CLOUD MODELS TEST")
print("=" * 60)

for model_id, name in models:
    print(f"\nTesting: {name} ({model_id})...")
    start = time.time()
    try:
        resp = completion(
            model=f"openai/{model_id}",
            messages=[{"role": "user", "content": prompt}],
            max_tokens=300,
            api_key="ollama",
            api_base="http://localhost:11434/v1",
            timeout=120
        )
        elapsed = time.time() - start
        answer = resp.choices[0].message.content.strip()
        print(f"  => SUCCESS ({elapsed:.1f}s)")
        print(f"  => Response:\n{answer[:400]}")
    except Exception as e:
        elapsed = time.time() - start
        err_msg = str(e)[:200]
        print(f"  => FAILED ({elapsed:.1f}s): {err_msg}")
    
    time.sleep(1)

print("\n" + "=" * 60)
print("TEST COMPLETE")
print("=" * 60)
