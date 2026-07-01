# -*- coding: utf-8 -*-
import io, os, re
d=r"D:\MT5_robot\017_CatBoost\.arbor\_intake\.arbor\tool_results"
out=[]
for f in sorted(os.listdir(d)):
    fp=os.path.join(d,f); txt=io.open(fp,encoding="utf-8",errors="ignore").read()
    out.append("### %s (%d chars)"%(f,len(txt)))
    if f.startswith("Bash"):
        # bash files: look for the command line near top
        head=txt[:400].replace(chr(10)," | ")
        out.append("  HEAD: "+head)
    if f.startswith("Read"):
        # read files: first non-empty content lines hint at what file was read
        first=txt[:300].replace(chr(10)," | ")
        out.append("  READ-HEAD: "+first)
        # detect markers of what file: look for 'class ', 'def ', 'MT5', 'config'
        for kw in ["MT5Credentials","class ","ROOT_DIR","SignalEngine","def main","config","director","mamba"]:
            if kw in txt: out.append("    contains: %s"%kw)
io.open(r"D:\MT5_robot\017_CatBoost\scripts\_arbor_sum.txt","w",encoding="utf-8").write("\n".join(out))
print("\n".join(out)[:3500])
