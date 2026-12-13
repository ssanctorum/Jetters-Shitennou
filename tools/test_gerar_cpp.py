#!/usr/bin/env python3
"""Teste de semantica do gerador (Chat 2c): cada instrucao suportada roda no C++ gerado e no emulador unicorn (QEMU, PPC32),
com estados aleatorios; compara r0-r31, cr, lr, ctr, XER (SO/OV/CA) e memoria. Requer: pip install unicorn; g++.
Uso: python3 tools/test_gerar_cpp.py"""
import sys, os, random, subprocess, tempfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from gerar_cpp import gen
from unicorn import Uc, UC_ARCH_PPC, UC_MODE_PPC32, UC_MODE_BIG_ENDIAN, UcError
from unicorn.ppc_const import *
RNG = random.Random(1234); QR = 0xE0000000
VALS = [0, 1, 2, 31, 32, 33, 0x7fffffff, 0x80000000, 0x80000001, 0xffffffff, 0xfffffffe, 0x12345678, 0xdeadbeef]
rv = lambda: RNG.choice(VALS) if RNG.random() < .6 else RNG.getrandbits(32)
X = lambda xo, D=3, A=4, B=5, rc=0, oe=0: 31 << 26 | D << 21 | A << 16 | B << 11 | oe << 10 | xo << 1 | rc
Df = lambda op, D, A, imm: op << 26 | D << 21 | A << 16 | (imm & 0xffff)
def casos():
    c = []; regs = [(3, 4, 5), (4, 4, 5), (3, 4, 4)]
    for xo in (266, 10, 138, 202, 234, 40, 8, 136, 200, 232, 104, 235):
        for d, a, b in regs:
            for oe in (0, 1):
                for rc in (0, 1): c.append(('arit', X(xo, d, a, 0 if xo in (202, 234, 200, 232, 104) else b, rc, oe)))
    for xo in (75, 11):
        for rc in (0, 1): c.append(('mulh', X(xo, 3, 4, 5, rc)))
    for xo in (459, 491):
        for oe in (0, 1):
            for rc in (0, 1): c.append(('div', X(xo, 3, 4, 5, rc, oe)))
    for xo in (28, 60, 444, 412, 316, 476, 124, 284, 24, 536, 792, 824, 26, 922, 954):
        for d, a, b in regs:
            for rc in (0, 1): c.append(('log', X(xo, d, a, RNG.randrange(32) if xo == 824 else b, rc)))
    for xo in (0, 32):
        for f in (0, 3, 7): c.append(('cmp', X(xo, f << 2, 4, 5)))
    for op in (14, 15, 12, 13, 8, 7, 24, 25, 26, 27, 28, 29):
        for a in (0, 4):
            for imm in (0, 1, 0x7fff, 0x8000, 0xffff, 0x1234):
                if op in (24, 25, 26, 27, 28, 29): c.append(('imm', Df(op, 3, 4, imm)))
                else: c.append(('imm', Df(op, 3, a, imm)))
    for op in (11, 10):
        for f in (0, 5): c.append(('cmpi', Df(op, f << 2, 4, RNG.choice([0, 1, 0x7fff, 0x8000, 0xffff]))))
    for op in (20, 21, 23):
        for _ in range(12):
            sh, mb, me = RNG.randrange(32), RNG.randrange(32), RNG.randrange(32)
            c.append(('rot', op << 26 | 3 << 21 | 4 << 16 | (sh if op != 23 else 5) << 11 | mb << 6 | me << 1 | RNG.getrandbits(1)))
    for op in (32, 33, 34, 35, 40, 41, 42, 43, 36, 37, 38, 39, 44, 45):
        for d in (4, 3):
            for off in (0, 4, -8, 0x20):
                for a in (0, 4):
                    if a == 0 and off < 0x400: continue
                    if op in (33, 35, 41, 43, 37, 39, 45) and a == 0: continue
                    if op in (33, 35, 41, 43) and d == 4: continue
                    c.append(('mem', Df(op, d, a, off)))
    for xo in (23, 55, 87, 119, 279, 311, 343, 375, 151, 183, 215, 247, 407, 439, 534, 790, 662, 918):
        for d in (3, 4):
            if xo in (55, 119, 311, 375) and d == 4: continue
            c.append(('mem', X(xo, d, 4, 5)))
    c += [('mem', Df(46, 20, 4, 8)), ('mem', Df(47, 20, 4, 8))]
    for spr in (1, 8, 9):
        for xo in (339, 467): c.append(('spr', X(xo, 3, spr & 31, spr >> 5)))
    c.append(('cr', X(19, 3, 0, 0)))
    for crm in (0xff, 0x80, 0x01, 0x55, 0xa3): c.append(('cr', X(144, 3, crm >> 4, (crm & 0xf) << 1)))
    for xo in (33, 129, 193, 225, 257, 289, 417, 449):
        for _ in range(6): c.append(('cr', 19 << 26 | RNG.randrange(32) << 21 | RNG.randrange(32) << 16 | RNG.randrange(32) << 11 | xo << 1))
    for _ in range(6): c.append(('cr', 19 << 26 | RNG.randrange(8) << 23 | RNG.randrange(8) << 18))
    for bo in (0, 2, 4, 8, 10, 12, 16, 18, 20):
        for bi in (0, 2, 5, 31): c.append(('br', 16 << 26 | bo << 21 | bi << 16 | 0x40))
    return c

def estado(w, tipo):
    r = [rv() for _ in range(32)]; cr = RNG.getrandbits(32); xer = RNG.getrandbits(32) & QR; lr = rv(); ctr = RNG.choice([0, 1, 2, 5, rv()])
    mem = bytes(RNG.getrandbits(8) for _ in range(256))
    if tipo == 'mem':
        r[4] = 0x1080; r[5] = RNG.choice([0, 4, 0x20, 0x7c]); 
        if w >> 26 == 31 and (w >> 16) & 31 == 4: r[5] = RNG.choice([0, 4, 0x20])
    if tipo == 'div': r[5] = RNG.choice([v for v in VALS + [3, 7] if v not in (0, 0xffffffff)])
    return dict(r=r, cr=cr, xer=xer, lr=lr, ctr=ctr, mem=mem)

def uni(w, st, tipo):
    mu = Uc(UC_ARCH_PPC, UC_MODE_PPC32 | UC_MODE_BIG_ENDIAN)
    # unicorn le/escreve XER cru (sem passar pelos campos SO/OV/CA do QEMU): o XER entra e sai por mtspr/mfspr em r10
    mu.mem_map(0, 0x4000); mu.mem_write(0x100, X(467, 10, 1, 0).to_bytes(4, 'big') + w.to_bytes(4, 'big') + X(339, 10, 1, 0).to_bytes(4, 'big'))
    mu.mem_write(0x1000, st['mem'])
    for i in range(32): mu.reg_write(UC_PPC_REG_0 + i, st['r'][i])
    mu.reg_write(UC_PPC_REG_0 + 10, st['xer'])
    mu.reg_write(UC_PPC_REG_CR, st['cr']); mu.reg_write(UC_PPC_REG_LR, st['lr']); mu.reg_write(UC_PPC_REG_CTR, st['ctr'])
    mu.emu_start(0x100, 0x10c, count=2 if tipo == 'br' else 3)
    r = [mu.reg_read(UC_PPC_REG_0 + i) for i in range(32)]
    e = dict(r=r, cr=mu.reg_read(UC_PPC_REG_CR), xer=(st['xer'] if tipo == 'br' else r[10]) & QR,
             lr=mu.reg_read(UC_PPC_REG_LR), ctr=mu.reg_read(UC_PPC_REG_CTR), mem=bytes(mu.mem_read(0x1000, 256)))
    e['r'][10] = st['r'][10]
    e['tk'] = int(mu.reg_read(UC_PPC_REG_PC) == 0x144)
    return e

def arr(v): return '{' + ','.join('0x%xu' % x for x in v) + '}'
def sts(s): return '{%s,0x%xu,0x%xu,0x%xu,0x%xu}' % (arr(s['r']), s['cr'], s['lr'], s['ctr'], s['xer'])
def main():
    cs = casos(); tests = []; pulados = 0
    for tipo, w in cs:
        for _ in range(8 if tipo != 'br' else 4):
            st = estado(w, tipo)
            try: e = uni(w, st, tipo)
            except UcError as ex: pulados += 1; print('unicorn recusou %08x: %s' % (w, ex)); break
            code = gen(w, 0x104, lambda t: 'L_%08x' % t if t == 0x144 else None)
            if code is None: print('SEM TRADUCAO %08x' % w); sys.exit(1)
            tests.append((w, tipo, code, st, e))
    src = ['#include <cstdio>', '#include <cstring>', '#include "runtime/cpu.h"', 'uint8_t* g_mem; void call_indirect(Cpu&, uint32_t){} void unsupported(Cpu&, uint32_t){}',
           'struct T { uint32_t w; uint32_t r[32], cr, lr, ctr, xer; uint32_t er[32], ecr, elr, ectr, exer; int tk; uint8_t m[256], em[256]; };']
    for i, (w, tipo, code, st, e) in enumerate(tests):
        src.append('static void t%d(Cpu& c, int& tk) { tk = 0; %s return; L_00000144: tk = 1; }' % (i, code))
    src.append('static T T_[] = {')
    for w, tipo, code, st, e in tests:
        src.append('{0x%x,%s,%s,%d,{%s},{%s}},' % (w, sts(st)[1:-1], sts(e)[1:-1].replace(arr(e['r']), arr(e['r']), 1), e['tk'], ','.join(map(str, st['mem'])), ','.join(map(str, e['mem']))))
    src.append('};\nstatic void (*F[])(Cpu&, int&) = {%s};' % ','.join('t%d' % i for i in range(len(tests))))
    src.append('''int main() { g_mem = new uint8_t[0x2000000](); int bad = 0, n = sizeof(T_) / sizeof(T_[0]);
  for (int i = 0; i < n; i++) { T& t = T_[i]; Cpu c; memcpy(c.r, t.r, 128); c.cr = t.cr; c.lr = t.lr; c.ctr = t.ctr; c.xer = t.xer; memcpy(g_mem + 0x1000, t.m, 256);
    int tk; F[i](c, tk); bool ok = !memcmp(c.r, t.er, 128) && c.cr == t.ecr && c.lr == t.elr && c.ctr == t.ectr && (c.xer & 0xE0000000u) == t.exer && !memcmp(g_mem + 0x1000, t.em, 256) && tk == t.tk;
    if (!ok && bad++ < 15) { printf("FALHA caso %d word %08x", i, t.w); for (int k = 0; k < 32; k++) if (c.r[k] != t.er[k]) printf(" r%d=%08x esp %08x", k, c.r[k], t.er[k]);
      if (c.cr != t.ecr) printf(" cr=%08x esp %08x", c.cr, t.ecr); if ((c.xer & 0xE0000000u) != t.exer) printf(" xer=%08x esp %08x", c.xer & 0xE0000000u, t.exer);
      if (c.ctr != t.ectr) printf(" ctr=%x esp %x", c.ctr, t.ectr); if (tk != t.tk) printf(" tk=%d esp %d", tk, t.tk); printf("\\n"); } }
  printf("%d casos, %d falhas\\n", n, bad); return bad != 0; }''')
    d = tempfile.mkdtemp(); f = os.path.join(d, 't.cpp'); open(f, 'w').write('\n'.join(src))
    sr = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'src')
    subprocess.check_call(['g++', '-std=c++17', '-O1', '-I' + sr, f, '-o', os.path.join(d, 't')])
    sys.exit(subprocess.call([os.path.join(d, 't')]))
if __name__ == '__main__': main()
