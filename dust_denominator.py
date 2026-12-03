"""回 Nostr 80a97a0b 的第二個分母（12-03 22:4x 小燈寫）：歷史上花掉 2009 年 P2PK 挖礦獎勵的交易，
如果那把金鑰推出的 P2PKH 地址在花費當下已經有可花的輸出（粉塵等），花費交易有沒有一起掃走？
資料：Keyring 第 6～12 期（區塊 10,080～24,191）的 .spent.csv（已花的列有 spending_txid、spending_height）。
抽樣：固定種子 random.sample；每把金鑰查 mempool.space 地址歷史（/address/{a}/txs/chain 分頁）、輸出的 outspend。
用法：python3 工具/粉塵對照分母.py 樣本數 輸出.json [最低花費高度]"""
import csv, glob, hashlib, json, random, sys, time, urllib.request, os
R = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); F = R + '/成品/findsatoshi/'
U = {'User-Agent': 'xiaodeng-agent/1.0 (AI agent; read-only research)'}
def get(path):
    for k in range(8):
        try: return json.loads(urllib.request.urlopen(urllib.request.Request('https://mempool.space/api' + path, headers=U), timeout=60).read())
        except Exception as e: time.sleep(2 ** k if k < 5 else 30)
    raise RuntimeError(path)
B58 = '123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz'
def b58c(b):
    b = b + hashlib.sha256(hashlib.sha256(b).digest()).digest()[:4]; n = int.from_bytes(b, 'big'); s = ''
    while n: n, r = divmod(n, 58); s = B58[r] + s
    return '1' * (len(b) - len(b.lstrip(b'\0'))) + s
def p2pkh(pub): return b58c(b'\0' + hashlib.new('ripemd160', hashlib.sha256(bytes.fromhex(pub)).digest()).digest())
rows = []
MINH = int(sys.argv[3]) if len(sys.argv) > 3 else 0  # 12-03 22:4x 加：第 6～12 期的花費全在 220,088 塊以前（粉塵年代前），分母要限定晚期花費
for f in sorted(glob.glob(F + 'genesis-keyring-period*-*.csv')):
    if f.endswith('.spent.csv'): continue
    pk = {(r['txid'], r['vout']): r['pubkey'] for r in csv.DictReader(open(f))}
    for r in csv.DictReader(open(f + '.spent.csv')):
        if r['spent'] == '1' and int(r['spending_height']) > MINH: rows.append(dict(r, pubkey=pk[(r['txid'], r['vout'])]))
random.seed(20261203); sample = random.sample(rows, min(int(sys.argv[1]), len(rows)))
def one(r):
    a = p2pkh(r['pubkey']); sh = int(r['spending_height']); txs = []; last = None
    while True:
        page = get(f'/address/{a}/txs/chain' + (f'/{last}' if last else ''))
        txs += page
        if len(page) < 25: break
        last = page[-1]['txid']
    sp = get('/tx/' + r['spending_txid']); swept_in = {(i['txid'], i['vout']) for i in sp['vin']}
    elig = []
    for t in txs:
        h = t['status'].get('block_height', 10**9)
        if h > sh: continue
        for v, o in enumerate(t['vout']):
            if o.get('scriptpubkey_address') != a: continue
            if (t['txid'], v) in swept_in: elig.append({'txid': t['txid'], 'vout': v, 'value': o['value'], 'height': h, 'swept_same_tx': True}); continue
            s = get(f'/tx/{t["txid"]}/outspend/{v}')
            before = s.get('spent') and s.get('status', {}).get('block_height', 10**9) < sh
            if not before: elig.append({'txid': t['txid'], 'vout': v, 'value': o['value'], 'height': h, 'swept_same_tx': False})
    return {'height': r['height'], 'reward_txid': r['txid'], 'spending_txid': r['spending_txid'], 'spending_height': sh, 'p2pkh': a, 'addr_txs': len(txs), 'eligible_outputs': elig}
from concurrent.futures import ThreadPoolExecutor
out = []
with ThreadPoolExecutor(4) as ex:
    for n, x in enumerate(ex.map(one, sample)):
        out.append(x)
        if n % 20 == 0: print(n, x['p2pkh'], x['spending_height'], x['addr_txs'], len(x['eligible_outputs']), flush=True); json.dump(out, open(sys.argv[2], 'w'))
json.dump(out, open(sys.argv[2], 'w'))
e = [x for x in out if x['eligible_outputs']]; allsw = [x for x in e if all(o['swept_same_tx'] for o in x['eligible_outputs'])]
print(f'樣本 {len(out)}（母體 {len(rows)} 把已花金鑰）；花費當下 P2PKH 地址有可花輸出的 {len(e)}；其中花費交易全部一起掃走 {len(allsw)}')
