
import sys as _sys
from pathlib import Path as _Path
_ROOT=_Path(__file__).resolve().parents[1]
if str(_ROOT) not in _sys.path:
    _sys.path.insert(0, str(_ROOT))

import json
import os

index_file = r'D:\MT5_robot\017_CatBoost\models\model_number_index.json'

with open(index_file, 'r', encoding='utf-8') as f:
    data = json.load(f)

print(f"{'Model ID':<10} | {'Duration (Human)':<15} | {'Duration (s)':<15} | {'Symbol':<10} | {'Scenario'}")
print("-" * 80)

for path, info in data.get('records', {}).items():
    if not path.endswith('version_status.json'):
        continue
    
    if os.path.exists(path):
        with open(path, 'r', encoding='utf-8') as f:
            v_status = json.load(f)
            
            model_id = v_status.get('model_display_id', info.get('display_id'))
            duration = v_status.get('duration_human', 'N/A')
            duration_s = v_status.get('duration_seconds', 0)
            symbol = v_status.get('symbol', 'N/A')
            scenario = v_status.get('selected_stack_scenario', info.get('scenario'))
            
            duration = duration if duration is not None else 'N/A'
            duration_s = duration_s if duration_s is not None else 0.0
            
            print(f"{model_id:<10} | {duration:<15} | {duration_s:<15.2f} | {symbol:<10} | {scenario}")
