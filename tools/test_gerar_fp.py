#!/usr/bin/env python3
"""Teste de semantica do gerador FP escalar (Chat 2d): cada instrucao roda no C++ gerado e no unicorn (QEMU PPC32) com estados aleatorios
(especiais: +-0, inf, NaN/sNaN, denormais, limites de single e de int32). Compara f0-f31, r0-r31, CR, memoria e FPSCR.RN
(FPSCR.FPCC tambem nos fcmp*). Multiplicacoes single (fmuls/fmadds/...): o QEMU nao arredonda frC a 25 bits (o Gekko sim), entao o oraculo roda a instrucao com frC ja arredondado, em registradores copiados (isso desfaz aliasing).
ps1: confere o preenchimento (Fill) das ops single escalares, frsp e lfs*. NAO compara: flags de excecao do FPSCR (nao modeladas), bits altos de fctiw/fctiwz/mffs (indefinidos),
CR1 quando o QEMU levanta excecao. NAO cobre paired singles (o unicorn nao os tem). Requer: pip install unicorn; g++.
Uso: python3 tools/test_gerar_fp.py"""
import sys, os, random, struct, subprocess, tempfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from gerar_cpp import gen
from unicorn import Uc, UC_ARCH_PPC, UC_MODE_PPC32, UC_MODE_BIG_ENDIAN, UcError
from unicorn.ppc_const import *
RNG = random.Random(int(os.environ.get('SEED', 4321)))
SPEC = [0, 1 << 63, 0x3ff0000000000000, 0xbff0000000000000, 0x4000000000000000, 0x3fe0000000000000, 0x7ff0000000000000, 0xfff0000000000000,
        0x7ff8000000000000, 0xfff8000000000000, 0x7ff0000000000001, 0xfff4000000000000, 1, 0x7fefffffffffffff, 0x36a0000000000000, 0x47efffffe0000000,
        0x47f0000000000000, 0x4340000000000000, 0x41dfffffffc00000, 0x41e0000000000000, 0xc1e0000000000000, 0xc1e0000000200000, 0x3ff8000000000000,
        0x4008000000000000, 0x4024000000000000, 0xc008000000000000, 0x3810000000000000]
def f64():
    k = RNG.random()
    if k < .45: return RNG.choice(SPEC)
    if k < .7:  # valor representavel em single
        return struct.unpack('>Q', struct.pack('>d', struct.unpack('>f', struct.pack('>I', RNG.getrandbits(32)))[0]))[0] if RNG.random() < .9 else RNG.choice(SPEC)
    if k < .85: return struct.unpack('>Q', struct.pack('>d', RNG.uniform(-100, 100)))[0]
    return RNG.getrandbits(64)
rv = lambda: RNG.getrandbits(32)
FP = lambda op, D, A, B, C, x5, rc=0: op << 26 | D << 21 | A << 16 | B << 11 | C << 6 | x5 << 1 | rc
FX = lambda D, A, B, xo, rc=0: 63 << 26 | D << 21 | A << 16 | B << 11 | xo << 1 | rc
def casos():
    c = []; regs = [(3, 4, 5, 6), (4, 4, 5, 6), (3, 4, 4, 4), (3, 4, 5, 3), (3, 3, 3, 3)]
    for op in (59, 63):
        for x5 in (18, 20, 21, 25, 28, 29, 30, 31):
            for d, a, b, cc in regs:
                for rc in (0, 1): c.append(('f', FP(op, d, a, b, 0 if x5 in (18, 20, 21) else cc, x5, rc) if x5 != 25 else FP(op, d, a, 0, cc, x5, rc)))  # campos reservados zerados (o QEMU recusa o contrario)
    for rc in (0, 1):
        for d, a, b, cc in regs: c.append(('f', FP(59, d, 0, b, 0, 24, rc))); c.append(('f', FP(63, d, 0, b, 0, 26, rc))); c.append(('f', FP(63, d, a, b, cc, 23, rc)))
    for xo in (0, 32):
        for f in (0, 3, 7): c.append(('cmp', FX(f << 2, 4, 5, xo)))
    for xo in (12, 14, 15, 40, 72, 136, 264):
        for d, b in ((3, 4), (4, 4)):
            for rc in (0, 1): c.append(('low' if xo in (14, 15) else 'f', FX(d, 0, b, xo, rc)))
    for rc in (0, 1): c.append(('low', FX(3, 0, 0, 583, rc)))
    for fm in (0xff, 0x01, 0x80, 0x03, 0x55): c.append(('f', 63 << 26 | fm << 17 | 4 << 11 | 711 << 1))
    for crf in (0, 7): c.append(('f', 63 << 26 | crf << 23 | RNG.randrange(16) << 12 | 134 << 1))
    for b in (30, 31, 29): c.append(('f', FX(b, 0, 0, 70))); c.append(('f', FX(b, 0, 0, 38)))
    for op in (48, 49, 50, 51, 52, 53, 54, 55):
        for d in (3, 4):
            for off in (0, 4, -8, 0x20):
                for a in (0, 4):
                    if a == 0 and off < 0x400: continue
                    if op in (49, 51, 53, 55) and a == 0: continue
                    c.append(('mem', op << 26 | d << 21 | a << 16 | (off & 0xffff)))
    for xo in (535, 567, 599, 631, 663, 695, 727, 759, 983):
        for d in (3, 4): c.append(('mem', 31 << 26 | d << 21 | 4 << 16 | 5 << 11 | xo << 1))
    return c
def estado(w, tipo):
    s = dict(r=[rv() for _ in range(32)], f=[f64() for _ in range(32)], p=[f64() for _ in range(32)], cr=rv(), fpscr=RNG.choice([0, 0, 0, 0, 1, 2, 3]), mem=bytes(RNG.getrandbits(8) for _ in range(256)))
    if tipo == 'mem': s['r'][4] = 0x1080; s['r'][5] = RNG.choice([0, 4, 0x20, 0x70])
    if w >> 26 == 63 and (w >> 1) & 0x3ff == 711: s['f'][4] = RNG.getrandbits(32)
    return s
def uni(w, st):
    mu = Uc(UC_ARCH_PPC, UC_MODE_PPC32 | UC_MODE_BIG_ENDIAN); mu.mem_map(0, 0x4000); mu.mem_write(0x100, w.to_bytes(4, 'big')); mu.mem_write(0x1000, st['mem'])
    mu.reg_write(UC_PPC_REG_MSR, mu.reg_read(UC_PPC_REG_MSR) | 0x2000)
    for i in range(32): mu.reg_write(UC_PPC_REG_0 + i, st['r'][i]); mu.reg_write(UC_PPC_REG_FPR0 + i, st['f'][i])
    mu.reg_write(UC_PPC_REG_CR, st['cr']); mu.reg_write(UC_PPC_REG_FPSCR, st['fpscr'])
    mu.emu_start(0x100, 0x104, count=1)
    return dict(r=[mu.reg_read(UC_PPC_REG_0 + i) for i in range(32)], f=[mu.reg_read(UC_PPC_REG_FPR0 + i) for i in range(32)],
                cr=mu.reg_read(UC_PPC_REG_CR), fpscr=mu.reg_read(UC_PPC_REG_FPSCR), mem=bytes(mu.mem_read(0x1000, 256)))
MULK = (25, 28, 29, 30, 31)
r25 = lambda u: u if (u >> 52) & 0x7ff == 0x7ff else ((u & 0xfffffffff8000000) + (u & 0x8000000)) & 0xffffffffffffffff
def oracle(w, st):
    op = w >> 26; x5 = (w >> 1) & 31
    if op != 59 or x5 not in MULK: return uni(w, st)
    A, B, C, D = (w >> 16) & 31, (w >> 11) & 31, (w >> 6) & 31, (w >> 21) & 31
    f = list(st['f']); f[10], f[11], f[12] = f[A], f[B], r25(f[C]); s2 = dict(st); s2['f'] = f
    e = uni(op << 26 | 13 << 21 | 10 << 16 | (0 if x5 == 25 else 11) << 11 | 12 << 6 | x5 << 1 | (w & 1), s2)
    ef = list(st['f']); ef[D] = e['f'][13]; e['f'] = ef; return e
def fill(w):  # ops que escrevem ps0 e ps1 (Dolphin: Fill)
    op = w >> 26; x5 = (w >> 1) & 31; xo = (w >> 1) & 0x3ff
    return op in (48, 49) or (op == 31 and xo in (535, 567)) or (op == 59 and x5 in (18, 20, 21, 24, 25, 28, 29, 30, 31)) or (op == 63 and xo == 12)
arr = lambda v: '{' + ','.join('0x%xull' % x for x in v) + '}'
def main():
    tests = []; ign = 0
    for tipo, w in casos():
        for _ in range(40 if tipo != 'mem' else 6):
            st = estado(w, tipo)
            try: e = oracle(w, st)
            except UcError as ex: print('unicorn recusou %08x: %s' % (w, ex)); break
            e['p'] = list(st['p']); d0 = (w >> 21) & 31
            if fill(w): e['p'][d0] = e['f'][d0]
            code = gen(w, 0x104, lambda t: None)
            if code is None: print('SEM TRADUCAO %08x' % w); sys.exit(1)
            crm = 0xffffffff
            if (tipo in ('f', 'low')) and w & 1 and (w >> 26) in (59, 63) and (e['fpscr'] >> 28): crm &= ~0x0f000000; ign += 1
            d = (w >> 21) & 31; fm = 0xffffffff if tipo != 'low' else 0
            tests.append((w, tipo, code, st, e, crm, d, 0xf003 if tipo == 'cmp' else 3, fm))
    src = ['#include <cstdio>', '#include <cstring>', '#include "runtime/cpu.h"', 'uint8_t* g_mem; void call_indirect(Cpu&, uint32_t){} [[noreturn]] void unsupported(Cpu&, uint32_t){ for(;;); }',
           'struct T { uint32_t w; uint32_t r[32]; uint64_t f[32]; uint32_t cr, fpscr; uint32_t er[32]; uint64_t ef[32]; uint32_t ecr, efpscr, crm, fpm, hi; int d, b; uint8_t m[256], em[256]; uint64_t p[32], ep[32]; };']
    for i, t in enumerate(tests): src.append('static void t%d(Cpu& c) { %s }' % (i, t[2]))
    src.append('static T T_[] = {')
    for w, tipo, code, st, e, crm, d, fpm, fm in tests:
        src.append('{0x%x,%s,%s,0x%x,0x%x,%s,%s,0x%x,0x%x,0x%x,0x%x,0x%x,%d,%d,{%s},{%s},%s,%s},' % (w, arr(st['r']), arr(st['f']), st['cr'], st['fpscr'], arr(e['r']), arr(e['f']), e['cr'], e['fpscr'], crm, fpm, fm, d, (w >> 11) & 31 if (w >> 1) & 0x3ff in (14, 15) and w >> 26 == 63 else -1, ','.join(map(str, st['mem'])), ','.join(map(str, e['mem'])), arr(st['p']), arr(e['p'])))
    src.append('};\nstatic void (*F[])(Cpu&) = {%s};' % ','.join('t%d' % i for i in range(len(tests))))
    src.append(r'''int main() { g_mem = new uint8_t[0x2000000](); int bad = 0, n = sizeof(T_) / sizeof(T_[0]);
  for (int i = 0; i < n; i++) { T& t = T_[i]; Cpu c; memcpy(c.r, t.r, 128); memcpy(c.f, t.f, 256); memcpy(c.p, t.p, 256); c.cr = t.cr; c.lr = c.ctr = c.xer = 0; c.fpscr = t.fpscr; fp_rn(c); memcpy(g_mem + 0x1000, t.m, 256);
    F[i](c); fesetround(FE_TONEAREST);
    bool ok = !memcmp(c.r, t.er, 128) && (c.cr & t.crm) == (t.ecr & t.crm) && (c.fpscr & t.fpm) == (t.efpscr & t.fpm) && !memcmp(g_mem + 0x1000, t.em, 256) && !memcmp(c.p, t.ep, 256);
    int bk = -1; for (int k = 0; k < 32; k++) { uint64_t m = (k == t.d && !t.hi) ? 0xffffffffull : ~0ull; if ((c.f[k] & m) != (t.ef[k] & m)) {
      bool ov = k == t.d && t.b >= 0 && !(t.f[t.b] >> 63) && !isnan_(t.f[t.b]) && (c.f[k] & m) == 0x7fffffffull && (t.ef[k] & m) == 0x80000000ull;  // fctiw: overflow positivo
      if (!ov) { ok = false; bk = k; } } }
    if (!ok && bad++ < 25) { printf("FALHA caso %d word %08x rn=%u", i, t.w, t.fpscr & 3); for (int k = 0; k < 32; k++) if (c.f[k] != t.ef[k] && k == bk) printf(" f%d=%016llx esp %016llx (entrada f3=%016llx f4=%016llx f5=%016llx f6=%016llx)", k, (unsigned long long)c.f[k], (unsigned long long)t.ef[k], (unsigned long long)t.f[3], (unsigned long long)t.f[4], (unsigned long long)t.f[5], (unsigned long long)t.f[6]);
      if (memcmp(g_mem + 0x1000, t.em, 256)) for (int k = 0; k < 256; k++) if (g_mem[0x1000 + k] != t.em[k]) { printf(" mem[%d]=%02x esp %02x (f_src=%016llx f3=%016llx f4=%016llx)", k, g_mem[0x1000 + k], t.em[k], (unsigned long long)t.f[(t.w >> 21) & 31], (unsigned long long)t.f[3], (unsigned long long)t.f[4]); break; }
      for (int k = 0; k < 32; k++) if (c.p[k] != t.ep[k]) printf(" p%d=%016llx esp %016llx", k, (unsigned long long)c.p[k], (unsigned long long)t.ep[k]);
      if ((c.cr & t.crm) != (t.ecr & t.crm)) printf(" cr=%08x esp %08x", c.cr, t.ecr); if ((c.fpscr & t.fpm) != (t.efpscr & t.fpm)) printf(" fpscr=%08x esp %08x", c.fpscr, t.efpscr); printf("\n"); } }
  printf("%d casos, %d falhas\n", n, bad); return bad != 0; }''')
    d = tempfile.mkdtemp(); f = os.path.join(d, 't.cpp'); open(f, 'w').write('\n'.join(src))
    sr = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'src')
    subprocess.check_call(['g++', '-std=c++17', '-O1', '-frounding-math', '-ffp-contract=off', '-I' + sr, f, '-o', os.path.join(d, 't')])
    print('CR1 mascarado em %d casos Rc=1 (excecao no QEMU)' % ign)
    sys.exit(subprocess.call([os.path.join(d, 't')]))
if __name__ == '__main__': main()
