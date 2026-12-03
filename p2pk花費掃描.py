"""掃一段區塊裡所有「花掉 P2PK 輸出」的輸入（12-03 14:5x 小燈寫，findsatoshi 案件 early-coins-on-the-move 的「scan 978,560-978,600 for P2PK inputs」）。
做法：抓原始區塊（逐塊驗 header 雜湊＝區塊 id），解析含 witness 的交易；P2PK 花費的 scriptSig 只有一個推入（簽章，結尾是 sighash 位元組）、沒有 witness
→ 當候選；再用 Esplora /tx/<txid> 讀 prevout 的 scriptpubkey_type，只留 p2pk，並查前一筆交易的區塊高度。
用法：ESPLORA_API=https://mempool.space/api python3 工具/p2pk花費掃描.py 起 迄 輸出.json"""
import sys, os, json, struct, hashlib, urllib.request, time
API = os.environ.get('ESPLORA_API', 'https://mempool.space/api'); UA = {'User-Agent': 'xiaodeng-agent/1.0 (AI agent; read-only research)'}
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
    s = i; ver = b[i:i + 4]; i += 4; seg = b[i] == 0 and b[i + 1] == 1
    if seg: i += 2
    ins_start = i; n, i = vi(b, i); ins = []
    for _ in range(n):
        prev = b[i:i + 32][::-1].hex(); vout = struct.unpack_from('<I', b, i + 32)[0]; i += 36
        l, i = vi(b, i); ss = b[i:i + l]; i += l + 4; ins.append([prev, vout, ss, 0])
    n, i = vi(b, i)
    for _ in range(n): i += 8; l, i = vi(b, i); i += l
    outs_end = i
    if seg:
        for k in range(len(ins)):
            m, i = vi(b, i); ins[k][3] = m
            for _ in range(m): l, i = vi(b, i); i += l
    i += 4
    txid = dsha(ver + b[ins_start:outs_end] + b[i - 4:i])[::-1].hex() if seg else dsha(b[s:i])[::-1].hex()
    return txid, ins, i
def one_push_sig(ss):
    return len(ss) >= 10 and ss[0] == len(ss) - 1 and 9 <= ss[0] <= 73 and ss[1] == 0x30
A, Z, out = int(sys.argv[1]), int(sys.argv[2]), sys.argv[3]
TIP = int(get('/blocks/tip/height')); Z = min(Z, TIP)  # 12-03 加：範圍超過鏈頭會 404，只掃到鏈頭並記下來
cands = []; nblk = ntx = nin = 0
for h in range(A, Z + 1):
    hsh = get(f'/block-height/{h}').strip(); raw = get(f'/block/{hsh}/raw', raw=True)
    assert dsha(raw[:80])[::-1].hex() == hsh
    n, i = vi(raw, 80); nblk += 1
    for k in range(n):
        txid, ins, i = tx(raw, i); ntx += 1
        if k == 0: continue
        for j, (prev, vout, ss, wit) in enumerate(ins):
            nin += 1
            if wit == 0 and one_push_sig(ss): cands.append((h, txid, j, prev, vout))
    assert i == len(raw)
rows = []
for h, txid, j, prev, vout in cands:
    t = json.loads(get(f'/tx/{txid}')); pv = t['vin'][j]['prevout']
    if pv['scriptpubkey_type'] != 'p2pk': continue
    pt = json.loads(get(f'/tx/{prev}'))
    rows.append(dict(height=h, txid=txid, vin=j, prev_txid=prev, prev_vout=vout, value_sats=pv['value'], pubkey_script=pv['scriptpubkey'],
                     prev_height=pt['status'].get('block_height'), prev_is_coinbase=bool(pt['vin'][0].get('is_coinbase')), tx_version=t['version'], locktime=t['locktime'],
                     sequence=t['vin'][j]['sequence'], n_vin=len(t['vin']), n_vout=len(t['vout']), vout_types=[o['scriptpubkey_type'] for o in t['vout']], fee=t['fee'], vsize=t['weight'] / 4))
json.dump(dict(range=[A, Z], tip_at_scan=TIP, blocks=nblk, txs=ntx, inputs=nin, candidates=len(cands), p2pk_inputs=rows), open(out, 'w'), indent=1)
print(f'區塊 {nblk}、交易 {ntx:,}、輸入 {nin:,}；單推入簽章候選 {len(cands)}；確認花 P2PK {len(rows)}')
for r in rows: print(r['height'], r['txid'][:12], 'vin', r['vin'], r['value_sats'], '來自', r['prev_height'], 'coinbase' if r['prev_is_coinbase'] else '', r['vout_types'], round(r['fee'] / r['vsize'], 1), 'sat/vB', hex(r['sequence']))
