
import json, os, io
out = io.StringIO()
def P(*a): print(*a, file=out)
RT = r"D:\MT5_robot\017_CatBoost\.runtime\jobs"
good = "api_backtest_20260625_182910_3677ef3b"   # manual, finished
bad  = "1cdd5588"
# resolve bad full id
import glob
cand = [os.path.basename(f)[:-5] for f in glob.glob(os.path.join(RT,"*"+bad+".json"))]
bad_id = cand[0] if cand else None
P("good:", good)
P("bad :", bad_id)
def load(jid):
    f = os.path.join(RT, jid+".json")
    d = json.load(open(f, encoding="utf-8", errors="replace"))
    return d.get("payload", d)
g = load(good); b = load(bad_id)
keys = sorted(set(g)|set(b))
P("\n%-26s | %-28s | %-28s" % ("KEY","GOOD(3677..finished)","BAD(1cdd..failed)"))
P("-"*92)
for k in keys:
    gv, bv = repr(g.get(k))[:28], repr(b.get(k))[:28]
    mark = "" if g.get(k)==b.get(k) else "  <-- DIFF"
    P("%-26s | %-28s | %-28s%s" % (k[:26], gv, bv, mark))
open(r"D:\MT5_robot\017_CatBoost\tools\_cmp.txt","w",encoding="utf-8").write(out.getvalue())
