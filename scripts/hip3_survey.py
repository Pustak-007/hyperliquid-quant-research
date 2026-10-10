import requests, json
U="https://api.hyperliquid.xyz/info"
def post(b): return requests.post(U,json=b,timeout=30).json()
rows=[]
for d in [x['name'] for x in post({"type":"perpDexs"}) if x]:
    try: meta,ctx=post({"type":"metaAndAssetCtxs","dex":d})
    except Exception as e: print(d,"ERR",e); continue
    for m,c in zip(meta['universe'],ctx):
        mark=float(c['markPx']); oi=float(c['openInterest'])*mark
        rows.append((d,m['name'],float(c['dayNtlVlm']),oi,float(c['funding'])*8760*100,
                     (mark/float(c['oraclePx'])-1)*1e4,m.get('maxLeverage'),m.get('onlyIsolated'),m.get('isDelisted',False)))
rows.sort(key=lambda r:-r[2])
print(len(rows),"markets;", sum(1 for r in rows if r[2]>=15e6),">= $15M vol;", sum(1 for r in rows if r[2]>=1e6),">= $1M")
print("dex  coin  vol24h$M  OI$M  fundAPR%  mark-oracle_bps  maxLev")
for r in rows[:30]: print(f"{r[0]:5}{r[1]:18}{r[2]/1e6:9.1f}{r[3]/1e6:8.1f}{r[4]:9.1f}{r[5]:9.1f}{r[6]:6}")
