"""回 Nostr 80a97a0b（12-04 01:4x 小燈寫）：早期 coinbase 獎勵（< 210,000 塊）的「花費」在任一 26 塊滾動窗內最多幾筆？
資料：已建好的 Genesis Keyring 各期 .spent.csv（每個 coinbase P2PK 輸出：spent、spending_txid、spending_height）。
樣本：只有已建的期數（不是全部 210,000 塊），輸出會印出涵蓋幾塊。
計數單位：花費交易（同一筆交易花多個輸出只算 1）與輸出各算一次。
用法：python3 工具/早期獎勵花費群聚.py [窗寬=26] [比較期起=500000] [比較期止=978572]"""
import csv, glob, sys, bisect, json, os
R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
W = int(sys.argv[1]) if len(sys.argv) > 1 else 26
A = int(sys.argv[2]) if len(sys.argv) > 2 else 500000
B = int(sys.argv[3]) if len(sys.argv) > 3 else 978572
files = sorted(f for f in glob.glob(R + '/成品/findsatoshi/genesis-keyring-period*-*.csv.spent.csv'))
cover = 0; outs = []; txh = {}
for f in files:
    a, b = map(int, os.path.basename(f).split('-')[3:5] if False else f.split('period')[1].split('.csv')[0].split('-')[1:3]); cover += b - a + 1
    for r in csv.DictReader(open(f)):
        if r['spent'] == '1' and r['spending_height']:
            h = int(r['spending_height']); outs.append(h); txh[r['spending_txid']] = h
def best(hs):
    hs = sorted(x for x in hs if A <= x <= B); bestn, at = 0, None
    for i, h in enumerate(hs):
        j = bisect.bisect_right(hs, h + W - 1); n = j - i
        if n > bestn: bestn, at = n, h
    return bestn, at, len(hs)
def ev(lo, hi, hs): return sum(lo <= x <= hi for x in hs)
res = {'periods': len(files), 'blocks_covered': cover, 'window': W, 'compare_from': A, 'compare_to': B}
res['tx'] = dict(zip(('max_in_window', 'window_start', 'total_spends_in_period'), best(txh.values())))
res['outputs'] = dict(zip(('max_in_window', 'window_start', 'total_spends_in_period'), best(outs)))
res['event_978573_978598'] = {'tx': ev(978573, 978598, txh.values()), 'outputs': ev(978573, 978598, outs)}
# 每個窗的分布：比較期內所有「至少 1 筆」的 26 塊窗（以花費高度為窗頭）的筆數分布
hs = sorted(x for x in txh.values() if A <= x <= B); dist = {}
for i, h in enumerate(hs):
    n = bisect.bisect_right(hs, h + W - 1) - i; dist[n] = dist.get(n, 0) + 1
res['tx_window_count_hist'] = dict(sorted(dist.items()))
print(json.dumps(res, ensure_ascii=False, indent=1))
