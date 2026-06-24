
import sys as _sys
from pathlib import Path as _Path
_ROOT=_Path(__file__).resolve().parents[1]
if str(_ROOT) not in _sys.path:
    _sys.path.insert(0, str(_ROOT))

import re
from collections import defaultdict
from datetime import datetime

log_file = r'D:\MT5_robot\017_CatBoost\logs\app.log'

start_times = {}
durations = defaultdict(list)

# Pattern example: 2026-06-21 03:59:56,492 | INFO | XLSTMChronosLabDirectorStack | Deep stack training start | timeframe=M15 | architecture=mamba | ...
# Pattern example: 2026-06-21 06:14:43,009 | INFO | XLSTMChronosLabDirectorStack | Deep stack training done | timeframe=M15 | architecture=mamba | ...

start_pattern = re.compile(r'^(\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2},\d{3}).*Deep stack training start \| timeframe=(\w+) \| architecture=(\w+)')
done_pattern = re.compile(r'^(\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2},\d{3}).*Deep stack training done \| timeframe=(\w+) \| architecture=(\w+)')

try:
    with open(log_file, 'r', encoding='utf-8') as f:
        for line in f:
            m_start = start_pattern.search(line)
            if m_start:
                time_str, tf, arch = m_start.groups()
                dt = datetime.strptime(time_str, '%Y-%m-%d %H:%M:%S,%f')
                start_times[(tf, arch)] = dt
                continue
            
            m_done = done_pattern.search(line)
            if m_done:
                time_str, tf, arch = m_done.groups()
                dt = datetime.strptime(time_str, '%Y-%m-%d %H:%M:%S,%f')
                if (tf, arch) in start_times:
                    duration = (dt - start_times[(tf, arch)]).total_seconds()
                    durations[arch].append(duration)
                    del start_times[(tf, arch)]

    print(f"{'Architecture':<15} | {'Avg Duration (s)':<20} | {'Total Duration (s)':<20} | {'Runs'}")
    print("-" * 70)
    for arch, times in sorted(durations.items(), key=lambda x: sum(x[1]), reverse=True):
        avg = sum(times) / len(times)
        total = sum(times)
        print(f"{arch:<15} | {avg:<20.2f} | {total:<20.2f} | {len(times)}")

except Exception as e:
    print(f"Error parsing log: {e}")
