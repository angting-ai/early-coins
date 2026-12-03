# SPDX-License-Identifier: MIT
"""回 80a97a0b c89a39b9（12-04 07:4x）：12-03 事件「最忙 26 塊窗」與「全跨度」並排、歷史（500,000～978,572）同寬窗最大值；22 期 vs 最初 19 期（去掉後補的 15～17 期）。
資料：公開/early-coins/data/late-spends-by-height-22-periods.json（500,000 塊後的每個早期獎勵花費）。
用法：python3 工具/早期獎勵窗比較.py"""
import json, bisect, os
R = os.path.dirname(os.path.abspath(__file__))
sp = json.load(open(R + '/data/late-spends-by-height-22-periods.json'))['spends']
def mx(pairs, W, A, B):  # pairs: (height, txid)；回 (交易數, 獎勵數, 窗頭)
    hs = sorted(h for h, _ in pairs if A <= h <= B); best = (0, 0, None)
    for h in sorted(set(hs)):
        inw = [(x, t) for x, t in pairs if h <= x <= h + W - 1]
        k = (len({t for _, t in inw}), len(inw), h)
        if k[:2] > best[:2]: best = k
    return best
res = {}
for name, excl in (('22_periods', set()), ('first_19_periods', {15, 16, 17})):
    pairs = [(x['spending_height'], x['spending_txid']) for x in sp if x['coinbase_height'] // 2016 + 1 not in excl]
    dec = [p for p in pairs if p[0] >= 978573]
    d = {'spends_total': len(pairs), 'dec3_rewards': len(dec), 'dec3_tx': len({t for _, t in dec})}
    if dec:
        lo, hi = min(h for h, _ in dec), max(h for h, _ in dec); d['dec3_span'] = [lo, hi, hi - lo + 1]
    for W in (26, 75):
        d[f'W{W}_dec3'] = mx(pairs, W, 978573, 10**7); d[f'W{W}_hist_max'] = mx(pairs, W, 500000, 978572)
    res[name] = d
print(json.dumps(res, indent=1))
