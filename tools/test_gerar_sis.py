#!/usr/bin/env python3
"""Teste das instrucoes de sistema do gerador (Chat 2e). Sequencias curtas (escreve e le de volta) rodam no C++ gerado e no unicorn (QEMU PPC32, modo supervisor);
compara r0-r31 e memoria. Cobre: mtmsr/mfmsr, mtsr/mfsr, mtsrin/mfsrin, mfspr/mtspr genericos (SRR0/1, SPRG0-3), dcbz, nops (sync/eieio/isync/dcb*/icbi).
mftb/mtspr TBL/TBU e o cache travado (0xE0000000, dcbz_l) NAO usam o unicorn (relogio real; ele nao tem dcbz_l): o esperado vem de um modelo aqui.
O cache travado tem de ser separado da RAM: escrever em 0xE00000xx nao pode aparecer em 0x000000xx (o teste zera os dois a cada caso).
tw/twi: o trap aparece no unicorn como UC_ERR_EXCEPTION; o esperado e 'trap_ chamado' <=> excecao (todas as 32 combinacoes de TO x operandos de borda).
NAO cobre: sc e rfi (so chamam ganchos do runtime, Chat 3), MSR com PR/IR/DR/LE/POW/ILE (mudam o modo do unicorn), efeitos colaterais de SPRs do Gekko (HID0, DEC, DMA, L2CR).
Requer: unicorn, g++. Uso: python3 tools/test_gerar_sis.py   (SEED=n)"""
import sys, os, random, subprocess, tempfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from gerar_cpp import gen
from unicorn import Uc, UC_ARCH_PPC, UC_MODE_PPC32, UC_MODE_BIG_ENDIAN, UcError
from unicorn.ppc_const import *
RNG = random.Random(int(os.environ.get('SEED', 77))); rv = lambda: RNG.getrandbits(32)
X = lambda xo, D=0, A=0, B=0: 31 << 26 | D << 21 | A << 16 | B << 11 | xo << 1
mfspr = lambda D, n: X(339, D, n & 31, n >> 5); mtspr = lambda S, n: X(467, S, n & 31, n >> 5); mftb = lambda D, n: X(371, D, n & 31, n >> 5)
EDGE = [0, 1, 5, 0xfffe, 0xffff, 0x7fff, 0x8000, 0x7fffffff, 0x80000000, 0xffffffff, 0xfffffffb, 0x80000001]
MSR_OK = 0x8000 | 0x1000 | 0x2000 | 0x0800 | 0x0100 | 0x0002  # EE ME FP FE0 FE1 RI
def seqs():
    c = []
    for _ in range(6): c.append(('uni', [X(146, 3), X(83, 4)], dict(r3=lambda: rv() & MSR_OK)))
    for sr in range(16): c.append(('uni', [X(210, 3, sr), X(595, 4, sr)], {}))
    for _ in range(8): c.append(('uni', [X(242, 3, 0, 5), X(659, 4, 0, 5)], dict(r5=lambda: rv())))
    for n in (26, 27, 272, 273, 274, 275): c.append(('uni', [mtspr(3, n), mfspr(4, n)], {}))
    for off in (0, 4, 0x1f, 0x20, 0x70): c.append(('uni', [X(1014, 0, 4, 5)], dict(r5=lambda off=off: off)))
    for xo in (598, 854, 86, 54, 278, 246, 982, 470):
        c.append(('uni', [X(xo, 0, 4, 5) if xo not in (598, 854) else X(xo)], {}))
    c.append(('uni', [19 << 26 | 150 << 1], {}))
    for to in range(32):
        c.append(('trap', [X(4, to, 3, 4)], dict(r3=lambda: RNG.choice(EDGE), r4=lambda: RNG.choice(EDGE))))
        c.append(('trap', [3 << 26 | to << 21 | 3 << 16 | (RNG.choice([0, 1, 5, 0xffff, 0x8000, 0x7fff]) & 0xffff)], dict(r3=lambda: RNG.choice(EDGE))))
    def tb1(r, tb0): e = list(r); e[5], e[6] = tb0 & 0xffffffff, tb0 >> 32; return e
    def tb2(r, tb0): e = list(r); e[5], e[6], e[7] = r[3], r[4], r[3]; return e
    c.append(('mod', [mftb(5, 268), mftb(6, 269)], {}, tb1))
    c.append(('mod', [mtspr(3, 284), mtspr(4, 285), mftb(5, 268), mftb(6, 269), mfspr(7, 268)], {}, tb2))
    # cache travado: stw/lwz em 0xE0000000 nao aparecem na RAM; dcbz_l zera so a linha de 32 B
    D_ = lambda op, rd, ra, d: op << 26 | rd << 21 | ra << 16 | (d & 0xffff)
    def lc1(r, tb0): e = list(r); e[5] = r[3]; e[6] = 0; return e
    c.append(('mod', [D_(36, 3, 4, 0x10), D_(32, 5, 4, 0x10), D_(32, 6, 7, 0x10)], dict(r4=lambda: 0xE0000000, r7=lambda: 0), lc1))
    def lc2(r, tb0): e = list(r); e[5] = 0; e[6] = 0; e[9] = r[3]; e[10] = r[3]; return e
    for off in (0x2c, 0x20, 0x3f):
        c.append(('mod', [D_(36, 3, 4, 0x20), D_(36, 3, 4, 0x3c), D_(36, 3, 4, 0x40), D_(36, 3, 4, 0x1c), 4 << 26 | 0 << 16 | 8 << 11 | 1014 << 1,
                          D_(32, 5, 4, 0x20), D_(32, 6, 4, 0x3c), D_(32, 9, 4, 0x40), D_(32, 10, 4, 0x1c)], dict(r4=lambda: 0xE0000000, r8=lambda off=off: 0xE0000000 + off), lc2))
    return c
def uni(ws, st):
    mu = Uc(UC_ARCH_PPC, UC_MODE_PPC32 | UC_MODE_BIG_ENDIAN); mu.mem_map(0, 0x4000)
    for i, w in enumerate(ws): mu.mem_write(0x100 + 4 * i, w.to_bytes(4, 'big'))
    mu.mem_write(0x1000, st['mem'])
    for i in range(32): mu.reg_write(UC_PPC_REG_0 + i, st['r'][i])
    mu.emu_start(0x100, 0x100 + 4 * len(ws), count=len(ws))
    return [mu.reg_read(UC_PPC_REG_0 + i) for i in range(32)], bytes(mu.mem_read(0x1000, 256))
arr = lambda v: '{' + ','.join('0x%xu' % x for x in v) + '}'
def main():
    tests = []
    for tipo, ws, ov, *mod in seqs():
        for _ in range(4):
            r = [rv() for _ in range(32)]; r[4] = 0x1080 if tipo == 'uni' and ws[0] >> 1 & 0x3ff == 1014 else r[4]; mem = bytes(RNG.getrandbits(8) for _ in range(256))
            if (ws[0] >> 1) & 0x3ff in (86, 54, 278, 246, 982, 470): r[4] = 0x1080; r[5] = RNG.choice([0, 4, 0x20])
            for k, f in ov.items(): r[int(k[1:])] = f()
            tb0 = RNG.getrandbits(64)
            trapped = 0
            if tipo == 'trap':
                try: er, em = uni(ws, dict(r=r, mem=mem))
                except UcError as e:
                    if 'EXCEPTION' not in str(e): print('unicorn recusou', [hex(w) for w in ws], e); break
                    er, em, trapped = list(r), mem, 1
            elif tipo == 'uni':
                try: er, em = uni(ws, dict(r=r, mem=mem))
                except UcError as e: print('unicorn recusou', [hex(w) for w in ws], e); break
            else: er = mod[0](r, tb0); em = mem
            code = ' '.join(gen(w, 0, lambda t: None) or (print('SEM TRADUCAO %08x' % w) or sys.exit(1)) for w in ws)
            tests.append((ws, code, r, mem, er, em, tb0, trapped))
    src = ['#include <cstdio>', '#include <cstring>', '#include "runtime/cpu.h"', 'uint8_t* g_mem; uint64_t g_tb; int g_trap; void trap_(Cpu&){ g_trap++; } void syscall_(Cpu&){} void rfi_(Cpu&){} void call_indirect(Cpu&, uint32_t){} [[noreturn]] void unsupported(Cpu&, uint32_t){ for(;;); }',
           'struct T { uint32_t r[32], er[32]; uint8_t m[256], em[256]; uint64_t tb; int n; uint32_t w0; int etrap; };']
    for i, t in enumerate(tests): src.append('static void t%d(Cpu& c) { %s }' % (i, t[1]))
    src.append('static T T_[] = {')
    for ws, code, r, mem, er, em, tb0, trapped in tests:
        src.append('{%s,%s,{%s},{%s},0x%xull,%d,0x%x,%d},' % (arr(r), arr(er), ','.join(map(str, mem)), ','.join(map(str, em)), tb0, len(ws), ws[0], trapped))
    src.append('};\nstatic void (*F[])(Cpu&) = {%s};' % ','.join('t%d' % i for i in range(len(tests))))
    src.append(r'''int main() { g_mem = new uint8_t[0x2000000](); int bad = 0, n = sizeof(T_) / sizeof(T_[0]);
  for (int i = 0; i < n; i++) { T& t = T_[i]; Cpu c; memset(&c, 0, sizeof c); memcpy(c.r, t.r, 128); memset(g_mem, 0, 0x100); memset(g_mem + 0x01c00000, 0, 0x4000); memcpy(g_mem + 0x1000, t.m, 256); g_tb = t.tb; g_trap = 0;
    F[i](c); bool ok = g_trap == t.etrap && !memcmp(c.r, t.er, 128) && !memcmp(g_mem + 0x1000, t.em, 256); for (int k = 0; k < 0x100; k++) if (g_mem[k]) ok = false;  // RAM baixa tem de continuar zerada
    if (!ok && bad++ < 20) { printf("FALHA caso %d word0 %08x", i, t.w0); for (int k = 0; k < 32; k++) if (c.r[k] != t.er[k]) printf(" r%d=%08x esp %08x", k, c.r[k], t.er[k]);
      for (int k = 0; k < 256; k++) if (g_mem[0x1000 + k] != t.em[k]) { printf(" mem[%d]=%02x esp %02x", k, g_mem[0x1000 + k], t.em[k]); break; } printf("\n"); } }
  printf("%d casos, %d falhas\n", n, bad); return bad != 0; }''')
    d = tempfile.mkdtemp(); f = os.path.join(d, 't.cpp'); open(f, 'w').write('\n'.join(src))
    sr = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'src')
    subprocess.check_call(['g++', '-std=c++17', '-O1', '-I' + sr, f, '-o', os.path.join(d, 't')])
    sys.exit(subprocess.call([os.path.join(d, 't')]))
if __name__ == '__main__': main()
