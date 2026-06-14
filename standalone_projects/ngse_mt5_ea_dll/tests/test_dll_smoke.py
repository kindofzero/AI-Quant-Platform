from __future__ import annotations

import ctypes
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
DLL_PATH = ROOT / "bin" / "ngse_bridge.dll"
MODEL_PATH = ROOT / "model_package" / "ngse_btcusd_m15.json"


def main() -> None:
    if not DLL_PATH.exists():
        raise SystemExit(f"DLL not found: {DLL_PATH}")
    dll = ctypes.WinDLL(str(DLL_PATH))
    dll.NgseVersion.restype = ctypes.c_int
    dll.NgseLoadModel.argtypes = [ctypes.c_wchar_p]
    dll.NgseLoadModel.restype = ctypes.c_int
    dll.NgsePredict.argtypes = [
        ctypes.c_double,
        ctypes.c_double,
        ctypes.c_double,
        ctypes.c_double,
        ctypes.c_double,
        ctypes.c_double,
        ctypes.c_double,
        ctypes.c_double,
        ctypes.c_double,
        ctypes.c_double,
        ctypes.c_double,
        ctypes.POINTER(ctypes.c_double),
        ctypes.POINTER(ctypes.c_double),
        ctypes.POINTER(ctypes.c_double),
        ctypes.POINTER(ctypes.c_double),
        ctypes.POINTER(ctypes.c_double),
        ctypes.POINTER(ctypes.c_double),
    ]
    dll.NgsePredict.restype = ctypes.c_int

    print("version", dll.NgseVersion())
    loaded = dll.NgseLoadModel(str(MODEL_PATH))
    print("loaded", loaded)
    if loaded != 1:
        raise SystemExit("model package failed to load")

    buy = ctypes.c_double()
    sell = ctypes.c_double()
    hold = ctypes.c_double()
    conf = ctypes.c_double()
    sl = ctypes.c_double()
    tp = ctypes.c_double()
    signal = dll.NgsePredict(
        68000.0,
        69100.0,
        67800.0,
        68950.0,
        1000.0,
        67500.0,
        68200.0,
        67000.0,
        68100.0,
        900.0,
        120.0,
        ctypes.byref(buy),
        ctypes.byref(sell),
        ctypes.byref(hold),
        ctypes.byref(conf),
        ctypes.byref(sl),
        ctypes.byref(tp),
    )
    print(
        {
            "signal": signal,
            "buy": round(buy.value, 4),
            "sell": round(sell.value, 4),
            "hold": round(hold.value, 4),
            "confidence": round(conf.value, 4),
            "sl_atr": sl.value,
            "tp_atr": tp.value,
        }
    )


if __name__ == "__main__":
    main()

