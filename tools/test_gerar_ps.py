#!/usr/bin/env python3
"""Teste do gerador de paired singles (Chat 2d-ii). O unicorn (QEMU) NAO tem ps_*, entao:
- ps_* aritmeticos: cada metade e comparada com o resultado do unicorn para a instrucao ESCALAR equivalente (fadds, fmuls, fmadds, fsel, fres...)
  rodada sobre os operandos daquela metade; o roteamento das metades (ps_sum, ps_merge, muls0/1, madds0/1, sel...) e o modelo escrito aqui (minha leitura da spec).
- psq_l/psq_st (+u, +x): modelo de referencia em Python escrito do zero (dequantizacao/quantizacao por GQR); o stfs do unicorn serve de oraculo so para o tipo float.
Compara r0-r31, f0-f31, ps1 (p) de todos os registradores, CR (sem CR1), memoria, e FPSCR.FPCC/RN nos ps_cmp*.
NAO cobre: dcbz_l; tipos de GQR reservados (1-3); NaN em quantizacao inteira (convencao minha); RN != 0 nos psq_*. Requer: unicorn, g++.
Uso: python3 tools/test_gerar_ps.py   (SEED=n muda a semente)"""
import sys, os, struct, math, subprocess, tempfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from gerar_cpp import gen
from test_gerar_fp import RNG, f64, rv, uni, FX, arr
SIGN = 1 << 63
SC = {'fdivs': (59, 18, 'ab'), 'fsubs': (59, 20, 'ab'), 'fadds': (59, 21, 'ab'), 'fmuls': (59, 25, 'ac'), 'fmsubs': (59, 28, 'abc'), 'fmadds': (59, 29, 'abc'),
      'fnmsubs': (59, 30, 'abc'), 'fnmadds': (59, 31, 'abc'), 'fsel': (63, 23, 'abc'), 'fres': (59, 24, 'b'), 'frsqrte': (63, 26, 'b')}
from test_gerar_fp import r25
def scal(kind, a, b, c, rn):
    op, x5, u = SC[kind]
    if kind in ('fmuls', 'fmsubs', 'fmadds', 'fnmsubs', 'fnmadds'): c = r25(c)  # multiplicador do Gekko: frC a 25 bits (o QEMU nao faz)
    w = op << 26 | 3 << 21 | (4 if 'a' in u else 0) << 16 | (5 if 'b' in u else 0) << 11 | (6 if 'c' in u else 0) << 6 | x5 << 1
    f = [0] * 32; f[4], f[5], f[6] = a, b, c
    return uni(w, dict(r=[0] * 32, f=f, cr=0, fpscr=rn, mem=bytes(256)))['f'][3]
def rsp(u):  # double -> single -> double (arredondamento para o vizinho)
    d = struct.unpack('>d', struct.pack('>Q', u))[0]
    try: g = struct.unpack('>f', struct.pack('>f', d))[0]
    except OverflowError: g = math.copysign(math.inf, d)
    return struct.unpack('>Q', struct.pack('>d', g))[0]
KIND = {18: 'fdivs', 20: 'fsubs', 21: 'fadds', 25: 'fmuls', 28: 'fmsubs', 29: 'fmadds', 30: 'fnmsubs', 31: 'fnmadds'}
def ref_ps(w, st):
    """devolve (f_D, p_D) esperados, ou ('cmp', cr, fpscr)"""
    x5 = (w >> 1) & 31; xo = (w >> 1) & 0x3ff; D = (w >> 21) & 31; A = (w >> 16) & 31; B = (w >> 11) & 31; C = (w >> 6) & 31; rn = st['fpscr']
    a = (st['f'][A], st['p'][A]); b = (st['f'][B], st['p'][B]); c = (st['f'][C], st['p'][C]); S = lambda k, x, y, z: scal(k, x, y, z, rn)
    if x5 in (18, 20, 21): return tuple(S(KIND[x5], a[k], b[k], 0) for k in (0, 1))
    if x5 == 25: return tuple(S('fmuls', a[k], 0, c[k]) for k in (0, 1))
    if x5 in KIND: return tuple(S(KIND[x5], a[k], b[k], c[k]) for k in (0, 1))
    if x5 in (12, 13): return tuple(S('fmuls', a[k], 0, c[x5 - 12]) for k in (0, 1))
    if x5 in (14, 15): return tuple(S('fmadds', a[k], b[k], c[x5 - 14]) for k in (0, 1))
    if x5 == 10: return (S('fadds', a[0], b[1], 0), c[1])
    if x5 == 11: return (c[0], S('fadds', a[0], b[1], 0))
    if x5 == 23: return tuple(S('fsel', a[k], b[k], c[k]) for k in (0, 1))
    if x5 == 24: return tuple(S('fres', 0, b[k], 0) for k in (0, 1))
    if x5 == 26: return tuple(rsp(S('frsqrte', 0, b[k], 0)) for k in (0, 1))
    mv = {40: lambda x: x ^ SIGN, 72: lambda x: x, 136: lambda x: x | SIGN, 264: lambda x: x & ~SIGN}
    if xo in mv: return tuple(mv[xo](b[k]) for k in (0, 1))
    mg = {528: (0, 0), 560: (0, 1), 592: (1, 0), 624: (1, 1)}
    if xo in mg: return (a[mg[xo][0]], b[mg[xo][1]])
    if xo in (0, 32, 64, 96):
        k = xo >> 6; e = uni(FX((w >> 21) & 31, 4, 5, xo & 0x3f), dict(r=[0] * 32, f=[0] * 4 + [a[k], b[k]] + [0] * 26, cr=st['cr'], fpscr=rn, mem=bytes(256)))
        return ('cmp', e['cr'], e['fpscr'])
    raise SystemExit('sem modelo %08x' % w)
# ---- modelo dos psq_* ----
def d2s_bits(v):  # double (bits) -> bits de single: oraculo = stfs do unicorn
    w = 54 << 26 | 3 << 21 | 4 << 16
    f = [0] * 32; f[3] = v; r = [0] * 32; r[4] = 0x1080
    return int.from_bytes(uni(w, dict(r=r, f=f, cr=0, fpscr=0, mem=bytes(256)))['mem'][0x80 + 4 * 0:0x84][:4], 'big') if False else None
STFS_CACHE = {}
def stfs_bytes(v):
    if v not in STFS_CACHE:
        f = [0] * 32; f[3] = v; r = [0] * 32; r[4] = 0x1080
        STFS_CACHE[v] = bytes(uni(52 << 26 | 3 << 21 | 4 << 16, dict(r=r, f=f, cr=0, fpscr=0, mem=bytes(256)))['mem'][0x80:0x84])
    return STFS_CACHE[v]
def s2d_ref(s):
    sg = s >> 31; e = (s >> 23) & 0xff; m = s & 0x7fffff
    if e == 0xff: return sg << 63 | 0x7ff << 52 | m << 29
    v = math.ldexp(m, -149) if e == 0 else math.ldexp(1 + m / 2 ** 23, e - 127)
    return struct.unpack('>Q', struct.pack('>d', -v if sg else v))[0]
def sc6(v): v &= 0x3f; return v - 64 if v & 32 else v
SZ = {0: 4, 4: 1, 5: 2, 6: 1, 7: 2}
def dq(mem, off, ty, sc):
    n = SZ[ty]; raw = int.from_bytes(mem[off:off + n], 'big')
    if ty == 0: return s2d_ref(raw)
    if ty in (6, 7): raw -= 1 << (8 * n) if raw >> (8 * n - 1) else 0
    return struct.unpack('>Q', struct.pack('>d', math.ldexp(raw, -sc)))[0]
def f32(d):
    try: return struct.unpack('>f', struct.pack('>f', d))[0]
    except OverflowError: return math.copysign(math.inf, d)
def qz(v, ty, sc):
    d = struct.unpack('>d', struct.pack('>Q', v))[0]; lo, hi = {4: (0, 255), 5: (0, 65535), 6: (-128, 127), 7: (-32768, 32767)}[ty]
    if d != d: return lo & ((1 << (8 * SZ[ty])) - 1)
    y = f32(d) * 2.0 ** sc
    if y != y: return lo & ((1 << (8 * SZ[ty])) - 1)
    y = min(max(math.trunc(y) if math.isfinite(y) else (hi if y > 0 else lo), lo), hi)
    return y & ((1 << (8 * SZ[ty])) - 1)
def ref_psq(w, st):
    op = w >> 26; D = (w >> 21) & 31; A = (w >> 16) & 31; r = list(st['r']); mem = bytearray(st['mem']); f = list(st['f']); p = list(st['p'])
    if op == 4:
        x6 = (w >> 1) & 0x3f; W = (w >> 10) & 1; I = (w >> 7) & 7; ea = (r[A] + r[(w >> 11) & 31]) & 0xffffffff if A else r[(w >> 11) & 31]; ld = x6 in (6, 38); upd = x6 in (38, 39)
    else:
        W = (w >> 15) & 1; I = (w >> 12) & 7; d = w & 0xfff; d -= 0x1000 if d & 0x800 else 0; ea = (r[A] + d) & 0xffffffff if A else d & 0xffffffff; ld = op < 58; upd = op in (57, 61)
    g = st['gqr'][I]; off = ea - 0x1000
    if ld:
        ty = (g >> 16) & 7; sc = sc6(g >> 24); n = SZ[ty]; f[D] = dq(mem, off, ty, sc); p[D] = struct.unpack('>Q', struct.pack('>d', 1.0))[0] if W else dq(mem, off + n, ty, sc)
    else:
        ty = g & 7; sc = sc6(g >> 8); n = SZ[ty]
        for k, v in enumerate((st['f'][D], st['p'][D])[:1 if W else 2]):
            b = stfs_bytes(v) if ty == 0 else qz(v, ty, sc).to_bytes(n, 'big'); mem[off + k * n:off + k * n + n] = b
    if upd: r[A] = ea
    return r, f, p, bytes(mem)
# ---- casos ----
PS = lambda D, A, B, C, x5, rc=0: 4 << 26 | D << 21 | A << 16 | B << 11 | C << 6 | x5 << 1 | rc
def casos():
    c = []; regs = [(3, 4, 5, 6), (4, 4, 5, 6), (3, 4, 4, 4), (3, 3, 3, 3), (3, 4, 5, 3)]
    for x5 in (18, 20, 21, 28, 29, 30, 31, 23, 10, 11):
        for d, a, b, cc in regs:
            for rc in (0, 1): c.append(('ps', PS(d, a, b, 0 if x5 in (18, 20, 21) else cc, x5, rc)))
    for x5 in (25, 12, 13):
        for d, a, b, cc in regs: c.append(('ps', PS(d, a, 0, cc, x5, RNG.getrandbits(1))))
    for x5 in (14, 15):
        for d, a, b, cc in regs: c.append(('ps', PS(d, a, b, cc, x5)))
    for x5 in (24, 26):
        for d, a, b, cc in regs: c.append(('ps', PS(d, 0, b, 0, x5, RNG.getrandbits(1))))
    for xo in (40, 72, 136, 264, 528, 560, 592, 624):
        for d, a, b, cc in regs: c.append(('ps', 4 << 26 | d << 21 | (a if xo >= 528 else 0) << 16 | b << 11 | xo << 1 | RNG.getrandbits(1)))
    for xo in (0, 32, 64, 96):
        for f in (0, 3, 7): c.append(('cmp', 4 << 26 | f << 23 | 4 << 16 | 5 << 11 | xo << 1))
    for op in (56, 57, 60, 61):
        for d in (3, 4):
            for off in (0, 4, -8, 0x20, 0x70):
                for W in (0, 1): c.append(('psq', op << 26 | d << 21 | 4 << 16 | W << 15 | RNG.randrange(8) << 12 | (off & 0xfff)))
    for x6 in (6, 7, 38, 39):
        for d in (3, 4):
            for W in (0, 1):
                for _ in range(3): c.append(('psq', 4 << 26 | d << 21 | 4 << 16 | 5 << 11 | W << 10 | RNG.randrange(8) << 7 | x6 << 1))
    return c
def gqr():
    ty = lambda: RNG.choice([0, 4, 5, 6, 7])
    return [ty() | RNG.getrandbits(5) << 3 | RNG.randrange(64) << 8 | RNG.getrandbits(2) << 14 | ty() << 16 | RNG.getrandbits(5) << 19 | RNG.randrange(64) << 24 | RNG.getrandbits(2) << 30 for _ in range(8)]
def estado(tipo):
    s = dict(r=[rv() for _ in range(32)], f=[f64() for _ in range(32)], p=[f64() for _ in range(32)], cr=rv(), fpscr=RNG.choice([0, 0, 0, 1, 2, 3]) if tipo != 'psq' else 0,
             mem=bytes(RNG.getrandbits(8) for _ in range(256)), gqr=gqr())
    if tipo == 'psq': s['r'][4] = 0x1080; s['r'][5] = RNG.choice([0, 4, 0x20, 0x70])
    return s
def main():
    tests = []
    for tipo, w in casos():
        for _ in range(60 if tipo != 'psq' else 25):
            st = estado(tipo)
            if (w >> 26) == 4 and (w >> 1) & 31 == 26: st['fpscr'] = 0  # o modelo Python so arredonda para o vizinho; ps_rsqrte com RN != 0 nao e testado
            er, ef, ep, em, ecr, efp = list(st['r']), list(st['f']), list(st['p']), st['mem'], st['cr'], 0
            if tipo == 'psq': er, ef, ep, em = ref_psq(w, st)
            else:
                e = ref_ps(w, st)
                if e[0] == 'cmp': ecr, efp = e[1], e[2]
                else: ef[(w >> 21) & 31], ep[(w >> 21) & 31] = e
            code = gen(w, 0x104, lambda t: None)
            if code is None: print('SEM TRADUCAO %08x' % w); sys.exit(1)
            tests.append((w, code, st, er, ef, ep, em, ecr, efp, 0xf003 if tipo == 'cmp' else 0))
    src = ['#include <cstdio>', '#include <cstring>', '#include "runtime/cpu.h"', 'uint8_t* g_mem; void call_indirect(Cpu&, uint32_t){} [[noreturn]] void unsupported(Cpu&, uint32_t){ for(;;); }',
           'struct T { uint32_t w; uint32_t r[32]; uint64_t f[32], p[32]; uint32_t gqr[8], cr, fpscr; uint32_t er[32]; uint64_t ef[32], ep[32]; uint32_t ecr, efpscr, fpm; uint8_t m[256], em[256]; };']
    for i, t in enumerate(tests): src.append('static void t%d(Cpu& c) { %s }' % (i, t[1]))
    src.append('static T T_[] = {')
    for w, code, st, er, ef, ep, em, ecr, efp, fpm in tests:
        src.append('{0x%x,%s,%s,%s,%s,0x%x,0x%x,%s,%s,%s,0x%x,0x%x,0x%x,{%s},{%s}},' % (w, arr(st['r']), arr(st['f']), arr(st['p']), '{' + ','.join('0x%xu' % x for x in st['gqr']) + '}', st['cr'], st['fpscr'],
                   arr(er), arr(ef), arr(ep), ecr, efp, fpm, ','.join(map(str, st['mem'])), ','.join(map(str, em))))
    src.append('};\nstatic void (*F[])(Cpu&) = {%s};' % ','.join('t%d' % i for i in range(len(tests))))
    src.append(r'''int main() { g_mem = new uint8_t[0x2000000](); int bad = 0, n = sizeof(T_) / sizeof(T_[0]);
  for (int i = 0; i < n; i++) { T& t = T_[i]; Cpu c; memcpy(c.r, t.r, 128); memcpy(c.f, t.f, 256); memcpy(c.p, t.p, 256); memcpy(c.gqr, t.gqr, 32); c.cr = t.cr; c.lr = c.ctr = c.xer = 0; c.fpscr = t.fpscr; fp_rn(c); memcpy(g_mem + 0x1000, t.m, 256);
    F[i](c); fesetround(FE_TONEAREST);
    bool ok = !memcmp(c.r, t.er, 128) && !memcmp(c.f, t.ef, 256) && !memcmp(c.p, t.ep, 256) && (c.cr & ~0x0f000000u) == (t.ecr & ~0x0f000000u) && (c.fpscr & t.fpm) == (t.efpscr & t.fpm) && !memcmp(g_mem + 0x1000, t.em, 256);
    if (!ok && bad++ < 25) { printf("FALHA caso %d word %08x", i, t.w);
      for (int k = 0; k < 32; k++) { if (c.f[k] != t.ef[k]) printf(" f%d=%016llx esp %016llx", k, (unsigned long long)c.f[k], (unsigned long long)t.ef[k]); if (c.p[k] != t.ep[k]) printf(" p%d=%016llx esp %016llx", k, (unsigned long long)c.p[k], (unsigned long long)t.ep[k]); if (c.r[k] != t.er[k]) printf(" r%d=%08x esp %08x", k, c.r[k], t.er[k]); }
      for (int k = 0; k < 256; k++) if (g_mem[0x1000 + k] != t.em[k]) { printf(" mem[%d]=%02x esp %02x", k, g_mem[0x1000 + k], t.em[k]); break; }
      if ((c.cr & ~0x0f000000u) != (t.ecr & ~0x0f000000u)) printf(" cr=%08x esp %08x", c.cr, t.ecr); if ((c.fpscr & t.fpm) != (t.efpscr & t.fpm)) printf(" fpscr=%08x esp %08x", c.fpscr, t.efpscr); printf("\n"); } }
  printf("%d casos, %d falhas\n", n, bad); return bad != 0; }''')
    d = tempfile.mkdtemp(); f = os.path.join(d, 't.cpp'); open(f, 'w').write('\n'.join(src))
    sr = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'src')
    subprocess.check_call(['g++', '-std=c++17', '-O1', '-frounding-math', '-ffp-contract=off', '-I' + sr, f, '-o', os.path.join(d, 't')])
    sys.exit(subprocess.call([os.path.join(d, 't')]))
if __name__ == '__main__': main()
