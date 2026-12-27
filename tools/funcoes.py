#!/usr/bin/env python3
"""Chat 2b: imagem dos 12 modulos JP (DOL + 11 .rel) com relocacoes aplicadas, descoberta de funcoes e cobertura.
Uso: python3 tools/funcoes.py pasta_dumps [saida.json]     (pasta com main.dol e os 11 .rel)
ENDERECOS DE TRABALHO (nao sao os do jogo): DOL no endereco real; .rel empacotados em sequencia a partir de REL_BASE,
na ordem de id (effect..w6). Tudo cabe em +-32 MB, entao REL24 entre modulos e sempre codificavel."""
import struct, sys, os, json, bisect
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from dolinfo import Dol
from relinfo import parse
from ppc import decode

REL_BASE = 0x80200000
NOMES = ['effect', 'title', 'normal', 'battle', 'bobaru', 'w1', 'w2', 'w3', 'w4', 'w5', 'w6']  # ids 1..11
ORIG = ['bl', 'entry', 'prolog', 'ponteiro', 'tail', 'lacuna', 'constante', 'manual']

class Img:
    """Memoria de trabalho: lista de secoes (addr, bytearray, exec, modulo, idx)."""
    def __init__(self): self.secs = []; self._ini = []
    def add(self, addr, data, ex, mod, idx): self.secs.append([addr, bytearray(data), ex, mod, idx])
    def fim(self): self.secs.sort(key=lambda s: s[0]); self._ini = [s[0] for s in self.secs]
    def find(self, a):
        k = bisect.bisect_right(self._ini, a) - 1
        if k >= 0:
            s = self.secs[k]
            if a < s[0] + len(s[1]): return s
        return None
    def w32(self, a):
        s = self.find(a); o = a - s[0]; return struct.unpack('>I', s[1][o:o + 4])[0]
    def set32(self, a, v):
        s = self.find(a); o = a - s[0]; s[1][o:o + 4] = struct.pack('>I', v & 0xffffffff)
    def set16(self, a, v):
        s = self.find(a); o = a - s[0]; s[1][o:o + 2] = struct.pack('>H', v & 0xffff)

def carregar(pasta):
    img = Img(); mods = {}
    dol = Dol(os.path.join(pasta, 'main.dol'))
    sa = {}
    for s in dol.sections:
        ex = s['kind'] == 'text'; k = ('t' if ex else 'd') + str(s['idx'])
        img.add(s['addr'], dol.d[s['off']:s['off'] + s['size']], ex, 0, k); sa[k] = s['addr']
    img.add(dol.bss_addr, bytes(dol.bss_size), False, 0, 'bss')
    mods[0] = dict(nome='main', base=min(s['addr'] for s in dol.sections), sec={}, entry=dol.entry)
    base = REL_BASE
    for mid, nome in enumerate(NOMES, 1):
        path = os.path.join(pasta, nome + '.rel'); r = parse(path); d = open(path, 'rb').read(); c = r['cab']
        assert c['id'] == mid, (nome, c['id'])
        al = max(c['align'], 4); sec = {}; a = (base + al - 1) // al * al; ini = a
        for s in r['secoes']:                      # primeiro as secoes com conteudo, depois o bss
            if s['len'] and not s['bss']:
                a = (a + al - 1) // al * al; img.add(a, d[s['off']:s['off'] + s['len']], s['exec'], mid, s['idx']); sec[s['idx']] = a; a += s['len']
        for s in r['secoes']:
            if s['bss']:
                al2 = max(c.get('bss_align', 8), 4); a = (a + al2 - 1) // al2 * al2; img.add(a, bytes(s['len']), False, mid, s['idx']); sec[s['idx']] = a; a += s['len']
        mods[mid] = dict(nome=nome, base=ini, fim=a, sec=sec, cab=c, imports=r['imports'], dados=d,
                         prolog=sec[c['prolog_sec']] + c['prolog'] if c['prolog_sec'] else None,
                         epilog=sec[c['epilog_sec']] + c['epilog'] if c['epilog_sec'] else None,
                         unres=sec[c['unres_sec']] + c['unresolved'] if c['unres_sec'] else None)
        base = (a + 0xfff) // 0x1000 * 0x1000
    assert base < 0x80000000 + 0x1800000, hex(base)
    img.fim()
    return img, mods, dol

def relocar(img, mods):
    cont = {}
    for mid in range(1, 12):
        m = mods[mid]; d = m['dados']
        for im in m['imports']:
            alvo = im['modulo']; p = im['off']; cur = 0; off = 0
            while True:
                o16, t, s, add = struct.unpack('>HBBI', d[p:p + 8]); p += 8; off += o16
                if t == 203: break
                if t == 202: cur = s; off = 0; continue
                if t in (201, 204): continue
                T = (add if alvo == 0 else mods[alvo]['sec'][s] + add) & 0xffffffff
                P = m['sec'][cur] + off; old = img.w32(P)
                if t == 1: img.set32(P, T)
                elif t == 4 or t == 3: img.set16(P, T)
                elif t == 5: img.set16(P, T >> 16)
                elif t == 6: img.set16(P, (T >> 16) + ((T >> 15) & 1))
                elif t == 2: img.set32(P, (old & ~0x3fffffc) | (T & 0x3fffffc))
                elif t == 10:
                    dist = (T - P); assert -(1 << 25) <= dist < (1 << 25), (m['nome'], hex(P), hex(T))
                    img.set32(P, (old & ~0x3fffffc) | (dist & 0x3fffffc))
                elif t in (7, 8, 9): img.set32(P, (old & ~0xfffc) | (T & 0xfffc))
                elif t == 11: img.set32(P, (old & ~0xfffc) | ((T - P) & 0xfffc))
                else: raise ValueError('tipo de reloc %d' % t)
                cont[t] = cont.get(t, 0) + 1
    return cont

def prologo(img, a):
    """a primeira instrucoes de a parecem abertura de funcao? (mflr r0, stwu r1,-n(r1) nas 3 primeiras; rlwinm r11,r1,0,27,31; blr)"""
    for k in range(3):
        s = img.find(a + 4 * k)
        if s is None or not s[2]: return False
        w = img.w32(a + 4 * k)
        if w == 0x7c0802a6 or (w >> 16) == 0x9421 and (w & 0x8000): return True
        if k == 0 and w in (0x542b06fe, 0x4e800020): return True   # pilha alinhada a 32 (psq) | funcao vazia (blr)
        if decode(w, a + 4 * k).mn is None: return False
    return False

def descobrir(img, mods):
    ex = [s for s in img.secs if s[2]]; exr = [(s[0], s[0] + len(s[1])) for s in ex]
    def em_exec(a): 
        s = img.find(a); return s is not None and s[2] and a % 4 == 0
    roots = {}
    def add(a, o):
        if a not in roots: roots[a] = o; return True
        return False
    add(mods[0]['entry'], 'entry')
    for a in json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'raizes_jp.json'))): add(int(a, 16), 'manual')   # funcoes que so aparecem em execucao (vtable com folha sem prologo)
    for mid in range(1, 12):
        for k in ('prolog', 'epilog', 'unres'):
            if mods[mid][k]: add(mods[mid][k], 'prolog')
    # bl e ponteiros em dados (so como candidatos)
    ptrs = set(); where = {}                       # where: alvo -> enderecos de dado que o apontam
    for s in img.secs:
        n = len(s[1]) // 4; w = struct.unpack('>%dI' % n, s[1][:n * 4]); a0 = s[0]
        if s[2]:
            for k, x in enumerate(w):
                if x >> 26 == 18 and x & 1:
                    i = decode(x, a0 + 4 * k); t = i.target()
                    if em_exec(t): add(t, 'bl')
        else:
            for k, x in enumerate(w):
                if x & 3 == 0 and 0x80003100 <= x < 0x80800000 and em_exec(x): ptrs.add(x); where.setdefault(x, []).append(a0 + 4 * k)
    def isolado(t):
        # ponteiro de funcao sem prologo (folha: li r4,0 ...): vem depois de blr/b/bctr e seus vizinhos em dados NAO apontam para perto (tabela de salto aponta dentro de uma funcao)
        pw = img.w32(t - 4) if img.find(t - 4) is not None and img.find(t - 4)[2] else 0
        if not (pw == 0x4e800020 or pw == 0x4e800420 or pw >> 26 == 18 and not pw & 1): return False
        for da in where[t]:
            for dv in (da - 4, da + 4):
                sd = img.find(dv)
                if sd and not sd[2]:
                    n = img.w32(dv)
                    if em_exec(n) and abs(n - t) < 0x1000: return False
        return decode(img.w32(t), t).mn is not None
    for t in sorted(ptrs):
        if t in roots or prologo(img, t) or isolado(t): add(t, 'ponteiro')
    # enderecos de codigo montados por lis+addi/ori (ex.: RealMode(&Config24MB)): so viram funcao se cairem numa lacuna e comecarem com instrucao valida
    consts = set()
    for s in ex:
        for k in range(len(s[1]) // 4 - 17):
            a0 = s[0] + 4 * k; x = img.w32(a0)
            if x >> 26 != 15 or (x >> 16) & 31: continue
            r = (x >> 21) & 31; hi = (x & 0xffff) << 16
            for q in range(a0 + 4, a0 + 68, 4):
                y = img.w32(q)
                if y >> 26 in (14, 24) and (y >> 16) & 31 == r:
                    lo = y & 0xffff; lo = lo - 0x10000 if (y >> 26 == 14 and lo & 0x8000) else lo; t = (hi + lo) & 0xffffffff
                    if em_exec(t) and decode(img.w32(t), t).mn is not None and img.w32(t) not in (0, 0x60000000): consts.add(t)
                    break
    jt = sorted(t for t in ptrs if t not in roots)   # alvos de jump table (dentro de funcoes), heuristica
    funcs = {}
    def caminhar(st):
        s = img.find(st); lim = s[0] + len(s[1]); pc = st; maxt = st; invalido = False
        while pc < lim:
            if pc != st and pc in roots: return pc, False
            w = img.w32(pc); i = decode(w, pc)
            if i.mn is None: return pc, True
            op = w >> 26; fim = False
            if op == 18 and not (w & 1):                    # b
                t = i.target()
                if t > pc and not (t in roots) and em_exec(t) and img.find(t) is s: maxt = max(maxt, t)
                elif t < st or img.find(t) is not s:
                    if em_exec(t): add(t, 'tail')
                fim = pc >= maxt
            elif op == 16 and not (w & 1):                  # bc
                t = i.target()
                if t > pc and t not in roots and img.find(t) is s: maxt = max(maxt, t)
            elif op == 19:
                xo = (w >> 1) & 0x3ff
                if xo == 16 and (w >> 21) & 31 == 20 and not (w & 1): fim = pc >= maxt   # blr
                elif xo == 528 and (w >> 21) & 31 == 20 and not (w & 1):                    # bctr
                    prox = min([r for r in roots if r > pc] or [lim]) if False else None
                    k = bisect.bisect_right(jt, pc); alvos = []
                    nr = nextroot(pc)
                    while k < len(jt) and jt[k] < nr and jt[k] < lim: alvos.append(jt[k]); k += 1
                    # so conta alvos proximos (<= 0x1000) para nao engolir funcoes sem referencia
                    alvos = [t for t in alvos if t - pc <= 0x1000]
                    if alvos: maxt = max(maxt, max(alvos))
                    fim = pc >= maxt
            pc += 4
            if fim: return pc, False
        return pc, False
    rs = []
    def nextroot(pc):
        k = bisect.bisect_right(rs, pc); return rs[k] if k < len(rs) else 1 << 32
    for _ in range(12):
        rs[:] = sorted(roots); n0 = len(roots); funcs = {}; dados = []
        for r in rs:
            fim, inv = caminhar(r); funcs[r] = fim
            if inv: dados.append(fim)
        # todo desvio (b/bc sem link) que sai da funcao onde esta vira inicio de funcao ('tail'): o gerador o emite como chamada e precisa de uma definicao
        for a, b in list(funcs.items()):
            for pc in range(a, b, 4):
                w = img.w32(pc); op = w >> 26
                if op in (16, 18) and not (w & 3):
                    off = w & 0x03fffffc if op == 18 else w & 0xfffc
                    t = (pc + (off - (1 << 26 if off >> 25 else 0) if op == 18 else off - (1 << 16 if off >> 15 else 0))) & 0xffffffff
                    if not (a <= t < b) and em_exec(t): add(t, 'tail')
        for t in sorted(consts):
            k = bisect.bisect_right(rs, t) - 1
            if t not in roots and not (k >= 0 and rs[k] <= t < funcs[rs[k]]): add(t, 'constante')
        # lacunas: primeira palavra nao coberta, valida e com prologo, vira funcao
        cob = sorted(funcs.items())
        for (a, b), (a2, _) in zip(cob, cob[1:] + [(1 << 32, 0)]):
            if b < a2:
                s = img.find(b)
                if s and s[2] and b % 4 == 0:
                    q = b
                    while q < min(a2, s[0] + len(s[1])) and img.w32(q) in (0, 0x60000000): q += 4
                    if q < min(a2, s[0] + len(s[1])) and prologo(img, q): add(q, 'lacuna')
        if len(roots) == n0: break
    return funcs, roots, dados

def cobertura(img, funcs):
    cob = {}
    for s in img.secs:
        if not s[2]: continue
        n = len(s[1]) // 4; cov = bytearray(n)
        for a, b in funcs.items():
            if s[0] <= a < s[0] + len(s[1]):
                for k in range((a - s[0]) // 4, min((b - s[0]) // 4, n)): cov[k] = 1
        fora = n - sum(cov)
        z = sum(1 for k in range(n) if not cov[k] and struct.unpack('>I', s[1][4 * k:4 * k + 4])[0] in (0, 0x60000000))
        inv = sum(1 for k in range(n) if not cov[k] and decode(struct.unpack('>I', s[1][4 * k:4 * k + 4])[0], 0).mn is None)
        cob[(s[3], s[4])] = (n, fora, z, inv)
    return cob

def verificar(img, funcs):
    """autoteste: sem sobreposicao; todo bl cai no inicio de uma funcao (devolve os que nao caem)."""
    cob = sorted(funcs.items()); assert all(b <= a2 for (a, b), (a2, _) in zip(cob, cob[1:])), 'funcoes sobrepostas'
    ruins = []
    for s in img.secs:
        if s[2]:
            for k in range(len(s[1]) // 4):
                a = s[0] + 4 * k; w = img.w32(a)
                if w >> 26 == 18 and w & 1 and decode(w, a).target() not in funcs: ruins.append((a, decode(w, a).target()))
    return ruins

def main():
    pasta = sys.argv[1]; img, mods, dol = carregar(pasta); rel = relocar(img, mods)
    print('relocacoes aplicadas:', rel)
    funcs, roots, dados = descobrir(img, mods); cob = cobertura(img, funcs)
    por = {}
    for a, b in funcs.items():
        s = img.find(a); por.setdefault(s[3], []).append((a, b, roots[a]))
    ruins = verificar(img, funcs); print('verificacao: sem sobreposicao; bl fora de inicio de funcao:', [(hex(a), hex(t)) for a, t in ruins])
    tot_n = tot_f = 0
    print('%-8s %8s %7s %9s %9s %7s %s' % ('modulo', 'palavras', 'funcs', 'fora', 'fora nop', 'invalid', 'origens'))
    for mid in range(12):
        n = sum(v[0] for k, v in cob.items() if k[0] == mid); f = sum(v[1] for k, v in cob.items() if k[0] == mid)
        z = sum(v[2] for k, v in cob.items() if k[0] == mid); iv = sum(v[3] for k, v in cob.items() if k[0] == mid)
        o = {}
        for a, b, c in por.get(mid, []): o[c] = o.get(c, 0) + 1
        print('%-8s %8d %7d %9d %9d %7d %s' % (mods[mid]['nome'], n, len(por.get(mid, [])), f, z, iv, o)); tot_n += n; tot_f += f
    print('TOTAL palavras de codigo %d | fora de funcao %d (%.2f%%) | funcoes %d' % (tot_n, tot_f, 100.0 * tot_f / tot_n, len(funcs)))
    if len(sys.argv) > 2:
        out = dict(versao=1, rel_base=REL_BASE, enderecos_de_trabalho=True,
                   modulos=[dict(id=i, nome=m['nome'], secoes={str(k): v for k, v in m['sec'].items()}, base=m['base']) for i, m in sorted(mods.items())],
                   origens=ORIG,
                   funcoes=[[img.find(a)[3], a, b, ORIG.index(roots[a])] for a, b in sorted(funcs.items())],
                   cobertura={'%d:%s' % k: dict(palavras=v[0], fora=v[1], fora_nop=v[2], invalidas=v[3]) for k, v in cob.items()},
                   reloc=rel)
        json.dump(out, open(sys.argv[2], 'w'), separators=(',', ':'))
if __name__ == '__main__': main()
