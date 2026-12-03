"""早期幣移動的「交易模板」對照組（12-03 19:3x 小燈寫，回應 Nostr 80a97a0b 的建議）。
問題：16 筆早期獎勵移動共用的模板（version 1、locktime 0、所有輸入 nSequence=0xfffffffd、只有 1 個輸出且是 P2WSH）
在同一段區塊裡、無關的交易中有多常見？
做法：抓原始區塊（驗 header 雜湊＝區塊 id），自己解析每筆交易的 version、locktime、每個輸入的 nSequence、輸出數與輸出腳本。
用法：python3 工具/模板對照組.py 978573 978598 輸出.json"""
import sys, os, json, struct, hashlib, urllib.request, time, collections
API = 'https://mempool.space/api'; UA = {'User-Agent': 'xiaodeng-agent/1.0 (AI agent; read-only research)'}
def get(p, raw=False):
    for i in range(6):
        try:
            b = urllib.request.urlopen(urllib.request.Request(API + p, headers=UA), timeout=60).read(); return b if raw else b.decode()
        except Exception as e: last = e; time.sleep(2 * (i + 1))
    raise last
dsha = lambda b: hashlib.sha256(hashlib.sha256(b).digest()).digest()
def vi(b, i):
    n = b[i]
    if n < 0xfd: return n, i + 1
    return (struct.unpack_from('<H', b, i + 1)[0], i + 3) if n == 0xfd else (struct.unpack_from('<I', b, i + 1)[0], i + 5) if n == 0xfe else (struct.unpack_from('<Q', b, i + 1)[0], i + 9)
def tx(b, i):
    s = i; ver = struct.unpack_from('<i', b, i)[0]; i += 4; seg = b[i] == 0 and b[i + 1] == 1
    if seg: i += 2
    n, i = vi(b, i); seqs = []; wit0 = []
    for _ in range(n):
        i += 36; l, i = vi(b, i); ss = b[i:i + l]; i += l; seqs.append(struct.unpack_from('<I', b, i)[0]); i += 4; wit0.append(ss)
    n, i = vi(b, i); outs = []
    for _ in range(n): i += 8; l, i = vi(b, i); outs.append(b[i:i + l]); i += l
    outs_end = i
    wits = []
    if seg:
        for k in range(len(seqs)):
            m, i = vi(b, i); wits.append(m)
            for _ in range(m): l, i = vi(b, i); i += l
    lt = struct.unpack_from('<I', b, i)[0]; i += 4
    txid = (dsha(b[s:s + 4] + b[s + 6:outs_end] + b[i - 4:i]) if seg else dsha(b[s:i]))[::-1].hex()
    return dict(txid=txid, ver=ver, lt=lt, seqs=seqs, outs=outs, scriptsigs=wit0, wits=wits or [0] * len(seqs)), i
p2wsh = lambda o: len(o) == 34 and o[0] == 0 and o[1] == 0x20
A, Z, out = int(sys.argv[1]), int(sys.argv[2]), sys.argv[3]
c = collections.Counter(); per = {}; hits = []
for h in range(A, Z + 1):
    hsh = get(f'/block-height/{h}').strip(); raw = get(f'/block/{hsh}/raw', raw=True)
    assert dsha(raw[:80])[::-1].hex() == hsh
    n, i = vi(raw, 80); bc = collections.Counter()
    for k in range(n):
        t, i = tx(raw, i)
        if k == 0: continue
        f1 = t['ver'] == 1; f2 = t['lt'] == 0; f3 = all(s == 0xfffffffd for s in t['seqs']); f4 = len(t['outs']) == 1 and p2wsh(t['outs'][0])
        nosegin = any(w == 0 for w in t['wits'])  # 至少一個非 segwit 輸入（P2PK／P2PKH 這類舊式輸入）
        if f1 and f2 and f3 and f4: hits.append(dict(height=h, txid=t['txid'], n_in=len(t['seqs']), legacy_in=sum(1 for w in t['wits'] if w == 0)))
        for key, v in [('全部交易', True), ('v1', f1), ('v1+locktime0', f1 and f2), ('v1+lt0+全RBF序號', f1 and f2 and f3),
                       ('單一P2WSH輸出', f4), ('完整模板', f1 and f2 and f3 and f4), ('完整模板+有舊式輸入', f1 and f2 and f3 and f4 and nosegin)]:
            if v: c[key] += 1; bc[key] += 1
    assert i == len(raw); per[h] = dict(bc)
    print(h, dict(bc), flush=True)
json.dump(dict(range=[A, Z], total=dict(c), per_block=per, full_template_txs=hits), open(out, 'w'), ensure_ascii=False, indent=1)
print('合計', dict(c))
