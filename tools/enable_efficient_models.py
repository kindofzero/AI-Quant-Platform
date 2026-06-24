
import sys as _sys
from pathlib import Path as _Path
_ROOT=_Path(__file__).resolve().parents[1]
if str(_ROOT) not in _sys.path:
    _sys.path.insert(0, str(_ROOT))

import os
import re

files_to_modify = [
    r'D:\MT5_robot\017_CatBoost\config.json',
    r'D:\MT5_robot\017_CatBoost\layer_presets.py'
]

replacements_py = [
    (re.compile(r'"enable_timesnet_layer":\s*False'), '"enable_timesnet_layer": True'),
    (re.compile(r'"enable_gru_layer":\s*False'), '"enable_gru_layer": True')
]

replacements_json = [
    (re.compile(r'"enable_timesnet_layer":\s*false'), '"enable_timesnet_layer": true'),
    (re.compile(r'"enable_gru_layer":\s*false'), '"enable_gru_layer": true')
]

for filepath in files_to_modify:
    if not os.path.exists(filepath):
        print(f"File not found: {filepath}")
        continue

    with open(filepath, 'r', encoding='utf-8') as f:
        content = f.read()

    original_content = content
    replacements = replacements_json if filepath.endswith('.json') else replacements_py

    for pattern, repl in replacements:
        content = pattern.sub(repl, content)

    if content != original_content:
        with open(filepath, 'w', encoding='utf-8') as f:
            f.write(content)
        print(f"Updated {filepath}")
    else:
        print(f"No changes needed in {filepath}")
