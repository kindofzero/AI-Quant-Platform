# -*- coding: utf-8 -*-
import os, sys, json, time, subprocess, datetime

ROOT = r"D:\MT5_robot\017_CatBoost"
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)
BASE_TERM_MATCH = r"FPMarketsPortable\terminal64.exe"   # base folder; backslash disambiguates from Portable2/3/4
RUNJOB  = os.path.join(ROOT, "tools", "run_job_worker.py")
ENQ     = os.path.join(ROOT, "reports", "common_grid_enqueued.json")
RT      = os.path.join(ROOT, ".runtime", "jobs")
STATUS  = os.path.join(ROOT, "tools", "_grid_drain_status.json")
LOG     = os.path.join(ROOT, "tools", "_grid_drain.log")
PSENV   = dict(os.environ, PYTHONUTF8="1", PYTHONIOENCODING="utf-8")

# Single-source-of-truth preflight (additive): skip jobs whose expected model
# is not the live active model, instead of silently backtesting the wrong model.
try:
    from tools import active_model_consistency as _amc
except Exception:
    _amc = None
FAMILY_BY_MODEL = {
    "M0057": "current", "M0058": "current", "M0059": "current",
    "M0060": "current", "M0061": "current",
    "M0041": "mamba2_ssd_lab", "M0051": "xlstm_chronos_lab", "M0033": "xlstm_chronos_lab",
}
_APP = None
def _get_app():
    global _APP
    if _APP is None and _amc is not None:
        _APP = _amc._load_app()
    return _APP

def preflight_active_matches(model, symbol="XAUUSD", timeframe="M15"):
    """Return (ok, active_display, consistent). ok=True means it is safe to run
    this job (active model == expected and sources consistent)."""
    if _amc is None:
        return True, None, None  # helper missing: do not block legacy behavior
    fam = FAMILY_BY_MODEL.get(model, "current")
    try:
        r = _amc.inspect(symbol, timeframe, fam, app=_get_app())
    except Exception as exc:
        log("   preflight ERROR: %r (running anyway)" % exc)
        return True, None, None
    active = r.get("guard_display_id")
    consistent = bool(r.get("consistent"))
    return (active == model and consistent), active, consistent

def log(msg):
    line = "%s %s" % (datetime.datetime.now().strftime("%H:%M:%S"), msg)
    try:
        with open(LOG, "a", encoding="utf-8") as f: f.write(line + "\n")
    except Exception: pass
    print(line, flush=True)

def ps(cmd):
    return subprocess.run(["powershell","-NoProfile","-Command",cmd],
                          capture_output=True, text=True, timeout=40)

def base_term_pids():
    out = ps("Get-CimInstance Win32_Process -Filter \"Name='terminal64.exe'\" | "
             "ForEach-Object { \"$($_.ProcessId)|$($_.CommandLine)\" }")
    pids = []
    for ln in (out.stdout or "").splitlines():
        if "|" in ln:
            pid, cmd = ln.split("|", 1)
            if BASE_TERM_MATCH.lower() in (cmd or "").lower():
                pids.append(pid.strip())
    return pids

def free_base_folder(wait=4):
    pids = base_term_pids()
    for pid in pids:
        ps("Stop-Process -Id %s -Force -ErrorAction SilentlyContinue" % pid)
        log("  freed stray base terminal pid=%s" % pid)
    if pids:
        time.sleep(wait)

def result_status(jid):
    rf = os.path.join(RT, jid + "_result.json")
    if not os.path.exists(rf): return None, ""
    try:
        d = json.load(open(rf, encoding="utf-8", errors="replace"))
    except Exception:
        return "?", ""
    st = d.get("status", "?")
    plog = os.path.join(RT, jid + "_process.log")
    tail = ""
    if os.path.exists(plog):
        try: tail = open(plog, encoding="utf-8", errors="replace").read()[-2000:]
        except Exception: pass
    return st, tail

def run_job(jid, timeout=480):
    r = subprocess.run([sys.executable, RUNJOB, "--root", ROOT, "--job-id", jid],
                       capture_output=True, text=True, timeout=timeout, env=PSENV, cwd=ROOT)
    return r.returncode

def main():
    ids = [j["job_id"] for j in json.load(open(ENQ, encoding="utf-8"))]
    meta = {j["job_id"]: (j.get("model_id"), j.get("window")) for j in json.load(open(ENQ, encoding="utf-8"))}
    total = len(ids)
    results = []
    ok = fail = skip = 0
    open(LOG, "w", encoding="utf-8").close()
    log("=== grid drain start: %d jobs ===" % total)
    for i, jid in enumerate(ids, 1):
        model, win = meta.get(jid, ("?", "?"))
        tag = "%s %s" % (model, win)
        status = {"done": i-1, "total": total, "ok": ok, "fail": fail, "skip": skip,
                  "current": "%s (%s)" % (jid[-8:], tag), "results": results}
        json.dump(status, open(STATUS, "w", encoding="utf-8"))

        # --- single-source-of-truth preflight ---
        safe, active, consistent = preflight_active_matches(model)
        if not safe:
            skip += 1
            reason = "active=%s consistent=%s (expected %s) - activate first" % (active, consistent, model)
            log("[%d/%d] %s SKIP: %s" % (i, total, tag, reason))
            results.append({"job_id": jid, "model": model, "window": win,
                            "status": "skipped", "reason": reason})
            json.dump({"done": i, "total": total, "ok": ok, "fail": fail, "skip": skip,
                       "current": None, "results": results}, open(STATUS, "w", encoding="utf-8"))
            continue

        attempt = 0; final = "failed"; reason = ""
        while attempt < 3:
            attempt += 1
            free_base_folder(wait=4)
            log("[%d/%d] %s try%d job=%s" % (i, total, tag, attempt, jid[-8:]))
            try:
                rc = run_job(jid)
            except subprocess.TimeoutExpired:
                rc = -99; log("   TIMEOUT")
            st, tail = result_status(jid)
            if st == "finished":
                final = "finished"; ok += 1; log("   -> finished (rc=%s)" % rc); break
            ipc = ("-10003" in tail) or ("IPC initialize failed" in tail) or ("Pipe server" in tail)
            reason = "IPC -10003" if ipc else (("status="+str(st)) if st else "no result")
            log("   -> FAIL (%s, rc=%s) attempt %d" % (reason, rc, attempt))
            if not ipc and st == "failed":
                break
            time.sleep(8)
        if final != "finished":
            fail += 1
        results.append({"job_id": jid, "model": model, "window": win,
                        "status": final, "reason": reason})
        json.dump({"done": i, "total": total, "ok": ok, "fail": fail, "skip": skip,
                   "current": None, "results": results}, open(STATUS, "w", encoding="utf-8"))
    log("=== drain done: ok=%d fail=%d skip=%d / %d ===" % (ok, fail, skip, total))

if __name__ == "__main__":
    main()
