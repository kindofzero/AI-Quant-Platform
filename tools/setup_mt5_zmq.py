
import sys as _sys
from pathlib import Path as _Path
_ROOT=_Path(__file__).resolve().parents[1]
if str(_ROOT) not in _sys.path:
    _sys.path.insert(0, str(_ROOT))


import os
import shutil
import subprocess
import urllib.request
import zipfile

print('1. Запуск QuestDB через Docker...')
try:
    subprocess.run('docker run -d -p 9000:9000 -p 9009:9009 -p 8812:8812 questdb/questdb', shell=True, check=True)
except Exception as e:
    print(f"Помилка Docker (можливо, він не запущений): {e}")

print('2. Пошук папки MT5...')
appdata = os.environ.get('APPDATA')
term_dir = os.path.join(appdata, 'MetaQuotes', 'Terminal')
mql5_dirs = []
if os.path.exists(term_dir):
    for d in os.listdir(term_dir):
        mql5_path = os.path.join(term_dir, d, 'MQL5')
        if os.path.isdir(mql5_path):
            mql5_dirs.append(mql5_path)

mql5_dir = mql5_dirs[0] if mql5_dirs else None
print(f'Знайдено MT5: {mql5_dir}')

if mql5_dir:
    print('3. Завантаження mql-zmq...')
    url = 'https://github.com/dingmaotu/mql-zmq/archive/refs/heads/master.zip'
    zip_path = 'mql-zmq.zip'
    urllib.request.urlretrieve(url, zip_path)
    
    print('4. Встановлення файлів у MT5...')
    with zipfile.ZipFile(zip_path, 'r') as zip_ref:
        zip_ref.extractall('mql_zmq_tmp')
        
    src_zmq = os.path.join('mql_zmq_tmp', 'mql-zmq-master', 'Include', 'Zmq')
    dest_zmq = os.path.join(mql5_dir, 'Include', 'Zmq')
    
    # Копіювання бібліотеки Zmq
    os.makedirs(dest_zmq, exist_ok=True)
    for item in os.listdir(src_zmq):
        s = os.path.join(src_zmq, item)
        d = os.path.join(dest_zmq, item)
        if os.path.isdir(s):
            shutil.copytree(s, d, dirs_exist_ok=True)
        else:
            shutil.copy2(s, d)
            
    # Копіювання радника
    expert_dest = os.path.join(mql5_dir, 'Experts', 'ZmqExpert.mq5')
    expert_src = os.path.join('institutional_engine', 'ZmqExpert.mq5')
    if os.path.exists(expert_src):
        shutil.copy2(expert_src, expert_dest)
    else:
        print("Файл ZmqExpert.mq5 не знайдено в institutional_engine.")
        
    print('5. Запуск ZeroMQ Python сервера...')
    subprocess.Popen('start cmd /k python institutional_engine/zmq_bridge.py', shell=True)
    print('УСПІШНО! Тепер відкрийте MT5, скомпілюйте ZmqExpert і перетягніть на графік.')
else:
    print("Папку MT5 не знайдено. Перевірте, чи встановлений MetaTrader 5.")
