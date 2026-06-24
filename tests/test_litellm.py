import os

from litellm import completion

os.environ["GEMINI_API_KEY"] = "AQ.Ab8RN6KzsE3eiCOAixhy3W7qxn5hd4t0bG0Xzw9-lZYrO6WLMg"

models_to_try = [
    "gemini/gemini-1.5-pro-002",
    "gemini/gemini-1.5-pro-001",
    "gemini/gemini-1.5-flash",
    "gemini/gemini-pro"
]

for model in models_to_try:
    print(f"Testing {model}...")
    try:
        response = completion(
            model=model,
            messages=[{"role": "user", "content": "hello"}],
            max_tokens=5
        )
        print(f"SUCCESS: {model}")
        break
    except Exception as e:
        print(f"FAILED: {model} -> {str(e)}")
