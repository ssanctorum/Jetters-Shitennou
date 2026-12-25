#!/usr/bin/env python3
"""Chat 2c: traduz instrucoes PowerPC (inteiros e desvios) para C++ sobre src/runtime/cpu.h.
Modulo: gen(w, pc, lab) -> C++ da instrucao | None se nao suportada.
  lab(t) devolve o nome do label se o alvo t esta na mesma funcao, senao None.
Script:  python3 tools/gerar_cpp.py pasta_dumps saida.cpp [N]   (N funcoes pequenas e 100% suportadas, so do DOL)"""
import sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

def sx(v, b): v &= (1 << b) - 1; return v - (1 << b) if v >> (b - 1) else v
def mask(mb, me):
    m1 = 0xffffffff >> mb; m2 = (0xffffffff << (31 - me)) & 0xffffffff
    return (m1 & m2) if mb <= me else (m1 | m2)
H = lambda v: '0x%08xu' % (v & 0xffffffff)
LOGIC = {28: '{a} & {b}', 60: '{a} & ~{b}', 444: '{a} | {b}', 412: '{a} | ~{b}', 316: '{a} ^ {b}', 476: '~({a} & {b})', 124: '~({a} | {b})', 284: '~({a} ^ {b})'}
# xo9 -> (a, b, cin, ca, usa OE) para adde(); o primeiro operando ja vem com ~ nos subf*
ARITH = {266: ('A', 'B', '0', 0), 10: ('A', 'B', '0', 1), 138: ('A', 'B', 'CA', 1), 202: ('A', '0', 'CA', 1), 234: ('A', '0xffffffffu', 'CA', 1),
         40: ('~A', 'B', '1', 0), 8: ('~A', 'B', '1', 1), 136: ('~A', 'B', 'CA', 1), 200: ('~A', '0', 'CA', 1), 232: ('~A', '0xffffffffu', 'CA', 1),
         104: ('~A', '0', '1', 0)}
CRL = {33: '!({a} | {b})', 129: '{a} & !{b}', 193: '{a} ^ {b}', 225: '!({a} & {b})', 257: '{a} & {b}', 289: '!({a} ^ {b})', 417: '{a} | !{b}', 449: '{a} | {b}'}
LD = {32: ('rd32', 0, 0), 33: ('rd32', 0, 1), 34: ('rd8', 0, 0), 35: ('rd8', 0, 1), 40: ('rd16', 0, 0), 41: ('rd16', 0, 1), 42: ('rd16', 1, 0), 43: ('rd16', 1, 1)}
ST = {36: ('wr32', 0), 37: ('wr32', 1), 38: ('wr8', 0), 39: ('wr8', 1), 44: ('wr16', 0), 45: ('wr16', 1)}
LDX = {534: ('rd32r', 0, 0), 790: ('rd16r', 0, 0), 23: ('rd32', 0, 0), 55: ('rd32', 0, 1), 87: ('rd8', 0, 0), 119: ('rd8', 0, 1), 279: ('rd16', 0, 0), 311: ('rd16', 0, 1), 343: ('rd16', 1, 0), 375: ('rd16', 1, 1)}
STX = {662: ('wr32r', 0), 918: ('wr16r', 0), 151: ('wr32', 0), 183: ('wr32', 1), 215: ('wr8', 0), 247: ('wr8', 1), 407: ('wr16', 0), 439: ('wr16', 1)}

def load(fn, sgn, upd, D, A, addr):
    v = '%s(ea)' % fn
    if sgn: v = '(uint32_t)(int32_t)(int16_t)%s' % v
    s = '{ uint32_t ea = %s; c.r[%d] = %s;%s }' % (addr, D, v, ' c.r[%d] = ea;' % A if upd else '')
    return s
def store(fn, upd, S, A, addr):
    return '{ uint32_t ea = %s; %s(ea, c.r[%d]);%s }' % (addr, fn, S, ' c.r[%d] = ea;' % A if upd else '')

FLD = {48: ('ldfs', 0), 49: ('ldfs', 1), 50: ('ldfd', 0), 51: ('ldfd', 1)}
FST = {52: ('stfs', 0), 53: ('stfs', 1), 54: ('stfd', 0), 55: ('stfd', 1)}
FLDX = {535: ('ldfs', 0), 567: ('ldfs', 1), 599: ('ldfd', 0), 631: ('ldfd', 1)}
FSTX = {663: ('stfs', 0), 695: ('stfs', 1), 727: ('stfd', 0), 759: ('stfd', 1)}
def genfp(w):
    """FP escalar (Chat 2d). None se a palavra nao e FP escalar suportada."""
    op = w >> 26; D = (w >> 21) & 31; A = (w >> 16) & 31; B = (w >> 11) & 31; C = (w >> 6) & 31
    rc = w & 1; x5 = (w >> 1) & 31; xo = (w >> 1) & 0x3ff; crf = (w >> 23) & 7
    f = lambda i: 'c.f[%d]' % i; cr1 = ' crf_set(c, 1, (c.fpscr >> 28) & 0xf);' if rc else ''
    ra = 'c.r[%d]' % A; rb = 'c.r[%d]' % B; simm = sx(w, 16)
    ea_d = ('(%s + %s)' % (ra, H(simm))) if A else H(simm); ea_x = ('(%s + %s)' % (ra, rb)) if A else rb
    def mem(fn, upd, reg, ea):
        if upd and A == 0: return None
        return '{ uint32_t ea = %s; %s(c, %d, ea);%s }' % (ea, fn, reg, ' c.r[%d] = ea;' % A if upd else '')
    if op in FLD: return mem(*FLD[op], D, ea_d)
    if op in FST: return mem(*FST[op], D, ea_d)
    if op == 31:
        if xo in FLDX: return mem(*FLDX[xo], D, ea_x)
        if xo in FSTX: return mem(*FSTX[xo], D, ea_x)
        if xo == 983: return '{ uint32_t ea = %s; wr32(ea, (uint32_t)%s); }' % (ea_x, f(D))
        return None
    if op not in (59, 63): return None
    s = 'true' if op == 59 else 'false'
    two = {18: 'fdiv_(%s, %s, %s)' % (f(A), f(B), s), 20: 'fsub_(%s, %s, %s)' % (f(A), f(B), s), 21: 'fadd_(%s, %s, %s)' % (f(A), f(B), s),
           25: 'fmul_(%s, %s, %s)' % (f(A), f(C), s)}
    fm = {28: ('false', 'true'), 29: ('false', 'false'), 30: ('true', 'true'), 31: ('true', 'false')}
    e = None
    if x5 in two: e = two[x5]
    elif x5 in fm: e = 'fma_(%s, %s, %s, %s, %s, %s)' % (f(A), f(C), f(B), fm[x5][0], fm[x5][1], s)
    elif x5 == 24 and op == 59: e = 'fres_(%s)' % f(B)
    elif op == 63 and x5 == 26: e = 'frsqrte_(%s)' % f(B)
    elif op == 63 and x5 == 23: e = 'fsel_(%s, %s, %s)' % (f(A), f(B), f(C))
    if e: return '%s = %s;%s%s' % (f(D), e, ' c.p[%d] = c.f[%d];' % (D, D) if op == 59 else '', cr1)  # ops single escalares preenchem ps1 (Dolphin: Fill); frsqrte so ps0
    if op == 59: return None
    if xo in (0, 32): return 'fcmp_(c, %d, %s, %s);' % (crf, f(A), f(B))
    e = {12: 'rsp_(%s)' % f(B), 14: 'fctiw_(%s, false)' % f(B), 15: 'fctiw_(%s, true)' % f(B), 40: '%s ^ F_SIGN' % f(B), 72: f(B),
         136: '%s | F_SIGN' % f(B), 264: '%s & ~F_SIGN' % f(B), 583: '0xfff8000000000000ull | c.fpscr'}.get(xo)
    if e: return '%s = %s;%s%s' % (f(D), e, ' c.p[%d] = c.f[%d];' % (D, D) if xo == 12 else '', cr1)  # frsp tambem preenche ps1
    if xo == 711: return 'mtfsf_(c, %d, (uint32_t)%s);%s' % ((w >> 17) & 0xff, f(B), cr1)
    if xo == 134: return 'mtfsf_(c, %d, %s);%s' % (0x80 >> crf, H((w >> 12 & 0xf) << (28 - 4 * crf)), cr1)
    if xo in (70, 38): return 'mtfsb_(c, %d, %d);%s' % (D, xo == 38, cr1)
    return None

def genps(w):
    """Paired singles (Chat 2d-ii): ps_* (op 4) e psq_* (op 4 e 56/57/60/61). None se nao suportada (tipos nao mapeados)."""
    op = w >> 26; D = (w >> 21) & 31; A = (w >> 16) & 31; B = (w >> 11) & 31; C = (w >> 6) & 31
    rc = w & 1; x5 = (w >> 1) & 31; xo = (w >> 1) & 0x3ff; crf = (w >> 23) & 7
    ra = 'c.r[%d]' % A; rb = 'c.r[%d]' % B; cr1 = ' crf_set(c, 1, (c.fpscr >> 28) & 0xf);' if rc else ''
    def q(fn, upd, W, I, ea):
        if upd and A == 0: return None
        return '{ uint32_t ea = %s; %s(c, %d, ea, %d, %d);%s }' % (ea, fn, D, W, I, ' c.r[%d] = ea;' % A if upd else '')
    if op in (56, 57, 60, 61):
        d = sx(w, 12); ea = ('(%s + %s)' % (ra, H(d))) if A else H(d)
        return q('psq_l' if op < 58 else 'psq_st', op in (57, 61), (w >> 15) & 1, (w >> 12) & 7, ea)
    if op != 4: return None
    if xo == 1014: return 'dcbz_(%s);' % (('(%s + %s)' % (ra, rb)) if A else rb)  # dcbz_l: com mp() a zona 0xE0000000 e separada da RAM
    if x5 in (6, 7):  # psq_lx/psq_stx/psq_lux/psq_stux: XO de 6 bits = 6, 7, 38, 39
        x6 = (w >> 1) & 0x3f
        if x6 not in (6, 7, 38, 39): return None
        ea = ('(%s + %s)' % (ra, rb)) if A else rb
        return q('psq_l' if x6 in (6, 38) else 'psq_st', x6 in (38, 39), (w >> 10) & 1, (w >> 7) & 7, ea)
    h = lambda i, k: 'c.f[%d]' % i if k == 0 else 'c.p[%d]' % i  # k=0 -> ps0, k=1 -> ps1
    put = lambda r0, r1: '{ uint64_t r0 = %s, r1 = %s; c.f[%d] = r0; c.p[%d] = r1; }%s' % (r0, r1, D, D, cr1)
    two = {18: 'fdiv_(%s, %s, true)', 20: 'fsub_(%s, %s, true)', 21: 'fadd_(%s, %s, true)'}
    fm = {28: ('false', 'true'), 29: ('false', 'false'), 30: ('true', 'true'), 31: ('true', 'false')}
    if x5 in two: return put(*[two[x5] % (h(A, k), h(B, k)) for k in (0, 1)])
    if x5 == 25: return put(*['fmul_(%s, %s, true)' % (h(A, k), h(C, k)) for k in (0, 1)])
    if x5 in fm: return put(*['fma_(%s, %s, %s, %s, %s, true)' % (h(A, k), h(C, k), h(B, k), fm[x5][0], fm[x5][1]) for k in (0, 1)])
    if x5 in (12, 13): return put(*['fmul_(%s, %s, true)' % (h(A, k), h(C, x5 - 12)) for k in (0, 1)])
    if x5 in (14, 15): return put(*['fma_(%s, %s, %s, false, false, true)' % (h(A, k), h(C, x5 - 14), h(B, k)) for k in (0, 1)])
    if x5 == 10: return put('fadd_(%s, %s, true)' % (h(A, 0), h(B, 1)), h(C, 1))
    if x5 == 11: return put(h(C, 0), 'fadd_(%s, %s, true)' % (h(A, 0), h(B, 1)))
    if x5 == 23: return put(*['fsel_(%s, %s, %s)' % (h(A, k), h(B, k), h(C, k)) for k in (0, 1)])
    if x5 == 24: return put(*['fres_(%s)' % h(B, k) for k in (0, 1)])
    if x5 == 26: return put(*['rsp_(frsqrte_(%s))' % h(B, k) for k in (0, 1)])
    mv = {40: '%s ^ F_SIGN', 72: '%s', 136: '%s | F_SIGN', 264: '%s & ~F_SIGN'}
    if xo in mv: return put(*[mv[xo] % h(B, k) for k in (0, 1)])
    mg = {528: (0, 0), 560: (0, 1), 592: (1, 0), 624: (1, 1)}
    if xo in mg: return put(h(A, mg[xo][0]), h(B, mg[xo][1]))
    if xo in (0, 32, 64, 96): return 'fcmp_(c, %d, %s, %s);' % (crf, h(A, xo >> 6), h(B, xo >> 6))
    return None

def trap(to, a, b):
    """tw/twi: TO = bits <s >s == <u >u (16 8 4 2 1). to=0 nunca; to=31 sempre."""
    if to == 0: return ';'
    if to == 31: return 'trap_(c);'
    cond = [t % (a, b) for bit, t in ((16, '(int32_t)%s < (int32_t)%s'), (8, '(int32_t)%s > (int32_t)%s'), (4, '%s == %s'), (2, '(uint32_t)%s < (uint32_t)%s'), (1, '(uint32_t)%s > (uint32_t)%s')) if to & bit]
    return 'if (%s) trap_(c);' % ' || '.join(cond)

def gen(w, pc, lab):
    r = genfp(w)
    if r is None: r = genps(w)
    if r is not None: return r
    op = w >> 26; D = (w >> 21) & 31; A = (w >> 16) & 31; B = (w >> 11) & 31
    rc = w & 1; oe = (w >> 10) & 1; simm = sx(w, 16); uimm = w & 0xffff; xo = (w >> 1) & 0x3ff; x9 = (w >> 1) & 0x1ff
    ra = 'c.r[%d]' % A; rb = 'c.r[%d]' % B; rd = 'c.r[%d]' % D
    cr = lambda r: ' cr0(c, %s);' % r if rc else ''
    crf = (w >> 23) & 7; nx = (pc + 4) & 0xffffffff
    ea_d = ('(%s + %s)' % (ra, H(simm))) if A else H(simm)
    ea_x = ('(%s + %s)' % (ra, rb)) if A else rb
    if w == 0x44000002: return 'syscall_(c);'
    if op == 3: return trap(D, ra, H(simm))
    if op == 31 and xo == 4: return trap(D, ra, rb)
    if op == 14: return '%s = %s;' % (rd, ('%s + %s' % (ra, H(simm))) if A else H(simm))
    if op == 15: return '%s = %s;' % (rd, ('%s + %s' % (ra, H(uimm << 16))) if A else H(uimm << 16))
    if op in (12, 13): return '%s = adde(c, %s, %s, 0, true, false);%s' % (rd, ra, H(simm), ' cr0(c, %s);' % rd if op == 13 else '')
    if op == 8: return '%s = adde(c, ~%s, %s, 1, true, false);' % (rd, ra, H(simm))
    if op == 7: return '%s = (uint32_t)((int32_t)%s * %d);' % (rd, ra, simm)
    if op in (24, 25, 26, 27): return '%s = %s %s %s;' % (ra, rd, '|' if op < 26 else '^', H(uimm << (16 if op & 1 else 0)))
    if op in (28, 29): return '%s = %s & %s; cr0(c, %s);' % (ra, rd, H(uimm << (16 if op == 29 else 0)), ra)
    if op == 11: return 'cmp_s(c, %d, (int32_t)%s, %d);' % (crf, ra, simm)
    if op == 10: return 'cmp_u(c, %d, %s, %s);' % (crf, ra, H(uimm))
    if op in (20, 21, 23):
        sh = B; mb = (w >> 6) & 31; me = (w >> 1) & 31; m = H(mask(mb, me))
        rot = 'rotl(%s, %s)' % (rd, ('%d' % sh) if op != 23 else '%s' % rb)
        e = {21: '%s & %s' % (rot, m), 23: '%s & %s' % (rot, m), 20: '(%s & %s) | (%s & ~%s)' % (rot, m, ra, m)}[op]
        return '%s = %s;%s' % (ra, e, cr(ra))
    if op in LD: fn, sg, up = LD[op]; return load(fn, sg, up, D, A, ea_d)
    if op in ST: fn, up = ST[op]; return store(fn, up, D, A, ea_d)
    if op == 46: return '{ uint32_t ea = %s; for (int i = %d; i < 32; i++, ea += 4) c.r[i] = rd32(ea); }' % (ea_d, D)
    if op == 47: return '{ uint32_t ea = %s; for (int i = %d; i < 32; i++, ea += 4) wr32(ea, c.r[i]); }' % (ea_d, D)
    if op == 31:
        if xo == 0: return 'cmp_s(c, %d, (int32_t)%s, (int32_t)%s);' % (crf, ra, rb)
        if xo == 32: return 'cmp_u(c, %d, %s, %s);' % (crf, ra, rb)
        if xo in LOGIC: return '%s = %s;%s' % (ra, LOGIC[xo].format(a=rd, b=rb), cr(ra))
        if xo == 24: return '%s = slw_(%s, %s);%s' % (ra, rd, rb, cr(ra))
        if xo == 536: return '%s = srw_(%s, %s);%s' % (ra, rd, rb, cr(ra))
        if xo == 792: return '%s = sraw_(c, %s, %s);%s' % (ra, rd, rb, cr(ra))
        if xo == 824: return '%s = sraw_(c, %s, %d);%s' % (ra, rd, B, cr(ra))
        if xo == 26: return '%s = cntlzw_(%s);%s' % (ra, rd, cr(ra))
        if xo == 922: return '%s = (uint32_t)(int32_t)(int16_t)%s;%s' % (ra, rd, cr(ra))
        if xo == 954: return '%s = (uint32_t)(int32_t)(int8_t)%s;%s' % (ra, rd, cr(ra))
        if xo in LDX: fn, sg, up = LDX[xo]; return load(fn, sg, up, D, A, ea_x)
        if xo in STX: fn, up = STX[xo]; return store(fn, up, D, A, ea_x)
        if xo == 19: return '%s = c.cr;' % rd
        if xo in (598, 854, 86, 470, 54, 278, 246, 982): return ';'  # sync eieio dcbf dcbi dcbst dcbt dcbtst icbi: sem cache/ordenacao no host
        if xo == 1014: return 'dcbz_(%s);' % ea_x
        if xo == 83: return '%s = c.msr;' % rd
        if xo == 146: return 'mtmsr_(c, %s);' % rd
        if xo == 595: return '%s = c.sr[%d];' % (rd, A & 15)
        if xo == 210: return 'c.sr[%d] = %s;' % (A & 15, rd)
        if xo == 659: return '%s = c.sr[%s >> 28];' % (rd, rb)
        if xo == 242: return 'c.sr[%s >> 28] = %s;' % (rb, rd)
        if xo == 371: return '%s = mfspr_(c, %d);' % (rd, A | (B << 5))
        if xo == 144:
            crm = (w >> 12) & 0xff; m = 0
            for i in range(8):
                if crm & (0x80 >> i): m |= 0xf << (28 - 4 * i)
            return 'c.cr = (c.cr & ~%s) | (%s & %s);' % (H(m), rd, H(m))
        if xo in (339, 467):
            spr = A | (B << 5); reg = {1: 'c.xer', 8: 'c.lr', 9: 'c.ctr', 920: 'c.hid2'}.get(spr) or ('c.gqr[%d]' % (spr - 912) if 912 <= spr <= 919 else None)
            if reg is None: return ('%s = mfspr_(c, %d);' % (rd, spr)) if xo == 339 else 'mtspr_(c, %d, %s);' % (spr, rd)
            return ('%s = %s;' % (rd, reg)) if xo == 339 else ('%s = %s;' % (reg, rd))
        if x9 in ARITH or x9 in (235, 75, 11, 459, 491):
            o = 'true' if oe and x9 not in (75, 11) else 'false'
            if x9 in ARITH:
                a, b, cin, ca = ARITH[x9]
                a = a.replace('A', ra); b = b.replace('B', rb); cin = cin.replace('CA', '((c.xer >> 29) & 1)')
                e = 'adde(c, %s, %s, %s, %s, %s)' % (a, b, cin, 'true' if ca else 'false', o)
            else:
                e = {235: 'mullw_(c, %s, %s, %s)' % (ra, rb, o), 75: 'mulhw_(%s, %s)' % (ra, rb), 11: 'mulhwu_(%s, %s)' % (ra, rb),
                     459: 'divwu_(c, %s, %s, %s)' % (ra, rb, o), 491: 'divw_(c, %s, %s, %s)' % (ra, rb, o)}[x9]
            return '%s = %s;%s' % (rd, e, cr(rd))
        return None
    if op == 19:
        if xo in CRL: return 'crb_set(c, %d, %s);' % (D, CRL[xo].format(a='crb(c, %d)' % A, b='crb(c, %d)' % B))
        if xo == 0: return 'crf_set(c, %d, (c.cr >> %d) & 0xf);' % (crf, 28 - 4 * ((w >> 18) & 7))
        if xo == 150: return ';'  # isync
        if xo == 50: return 'rfi_(c); return;'
        if xo in (16, 528):
            lk = rc; always = (D & 0x14) == 0x14
            c_ = 'true' if always else 'cond(c, %d, %d)' % (D, A)
            src = 'c.lr' if xo == 16 else 'c.ctr'
            if lk: return '{ uint32_t t = %s; if (%s) { c.lr = %s; call_indirect(c, t); } }' % (src, c_, H(nx))
            if xo == 16: return 'if (%s) return;' % c_
            return 'if (%s) { call_indirect(c, c.ctr); return; }  // INCERTO: se for jump table, o salto fica dentro da funcao' % c_
        return None
    if op in (16, 18):
        if op == 18: t = (w & 0x03fffffc); t = sx(t, 26); aa = (w >> 1) & 1; tgt = (t if aa else pc + t) & 0xffffffff; always = True; c_ = None
        else: t = sx(w & 0xfffc, 16); aa = (w >> 1) & 1; tgt = (t if aa else pc + t) & 0xffffffff; always = (D & 0x14) == 0x14; c_ = 'true' if always else 'cond(c, %d, %d)' % (D, A)
        l = lab(tgt) if not (w & 1) else None
        if w & 1: call = 'call_indirect(c, %s)' % H(tgt) if aa else 'f_%08x(c)' % tgt; body = 'c.lr = %s; %s;' % (H(nx), call)
        elif l: body = ('RT_LOOP(c); ' if tgt <= pc else '') + 'goto %s;' % l   # desvio para tras: ponto de poll de interrupcao do runtime
        else: body = ('call_indirect(c, %s); return;' % H(tgt)) if aa else 'f_%08x(c); return;' % tgt
        if op == 18: return body
        if not always: body = '{ %s }' % body
        return ('if (%s) %s' % (c_, body)) if not always else body
    return None

def main():
    import subprocess
    from funcoes import carregar, relocar
    pasta, saida = sys.argv[1], sys.argv[2]; n = int(sys.argv[3]) if len(sys.argv) > 3 else 20
    img, mods, dol = carregar(pasta); relocar(img, mods)
    fj = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'out', 'jp_funcoes.json')))
    escolhidas = []; chamadas = set()
    for mid, a, b, _ in fj['funcoes']:
        if mid != 0 or not (8 <= (b - a) // 4 <= 60): continue
        ini = a; ok = True; corpo = []
        lab = lambda t, a=a, b=b: 'L_%08x' % t if a <= t < b else None
        for pc in range(a, b, 4):
            w = img.w32(pc); s = gen(w, pc, lab)
            if s is None: ok = False; break
            corpo.append((pc, s))
        if ok: escolhidas.append((a, b, corpo))
        if len(escolhidas) == n: break
    # alvos internos de desvio -> labels
    out = ['#include "runtime/cpu.h"', '// gerado por tools/gerar_cpp.py: %d funcoes do DOL JP (amostra)' % len(escolhidas)]
    nomes = {a for a, _, _ in escolhidas}
    for a, b, corpo in escolhidas:
        for _, s in corpo:
            import re
            for t in re.findall(r'\bf_([0-9a-f]{8})\(c\)', s):
                chamadas.add(int(t, 16))
    for t in sorted(chamadas): out.append('void f_%08x(Cpu& c);' % t)
    for a, b, corpo in escolhidas:
        usados = {m for _, s in corpo for m in re.findall(r'L_[0-9a-f]{8}', s)}
        out.append('void f_%08x(Cpu& c) {' % a)
        for pc, s in corpo:
            if 'L_%08x' % pc in usados: out.append('L_%08x:' % pc)
            out.append('  // %08x: %08x\n  %s' % (pc, img.w32(pc), s))
        out.append('}')
    open(saida, 'w').write('\n'.join(out) + '\n')
    print('%d funcoes escritas em %s' % (len(escolhidas), saida))
if __name__ == '__main__': main()
