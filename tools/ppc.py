#!/usr/bin/env python3
"""Chat 2a: decodificador PowerPC 750CL (Gekko, GameCube), incluindo paired singles.
Uso como modulo:  from ppc import decode;  i = decode(0x9421ffe0, 0x80003100)
Uso como script:  python3 tools/ppc.py 0x7c0802a6 [...]   (imprime mnemonico e campos)
O mnemonico segue o estilo "raw" do binutils (sem apelidos): addi, bc, bclr, mfspr, ...
Sufixos: 'o' (OE), '.' (Rc); em desvios 'l' (LK) antes de 'a' (AA): ex. 'addo.', 'bcla'.
mn == None significa palavra nao decodificavel (dado no meio do codigo, opcode 0 etc.)."""
import sys

def sx(v, bits):
    v &= (1 << bits) - 1
    return v - (1 << bits) if v >> (bits - 1) else v

# (nome, flags)  R = tem Rc, O = tem OE
OP31 = {
    0: 'cmp', 4: 'tw', 11: 'mulhwu R', 19: 'mfcr', 20: 'lwarx', 23: 'lwzx', 24: 'slw R', 26: 'cntlzw R', 28: 'and R',
    32: 'cmpl', 54: 'dcbst', 55: 'lwzux', 60: 'andc R', 75: 'mulhw R', 83: 'mfmsr', 86: 'dcbf', 87: 'lbzx', 119: 'lbzux',
    124: 'nor R', 144: 'mtcrf', 146: 'mtmsr', 150: 'stwcx. R', 151: 'stwx', 183: 'stwux', 210: 'mtsr', 215: 'stbx',
    242: 'mtsrin', 246: 'dcbtst', 247: 'stbux', 278: 'dcbt', 279: 'lhzx', 284: 'eqv R', 306: 'tlbie', 310: 'eciwx',
    311: 'lhzux', 316: 'xor R', 339: 'mfspr', 343: 'lhax', 370: 'tlbia', 371: 'mftb', 375: 'lhaux', 407: 'sthx',
    412: 'orc R', 438: 'ecowx', 439: 'sthux', 444: 'or R', 467: 'mtspr', 470: 'dcbi', 476: 'nand R', 512: 'mcrxr',
    533: 'lswx', 534: 'lwbrx', 535: 'lfsx', 536: 'srw R', 566: 'tlbsync', 567: 'lfsux', 595: 'mfsr', 597: 'lswi',
    598: 'sync', 599: 'lfdx', 631: 'lfdux', 659: 'mfsrin', 661: 'stswx', 662: 'stwbrx', 663: 'stfsx', 695: 'stfsux',
    725: 'stswi', 727: 'stfdx', 759: 'stfdux', 790: 'lhbrx', 792: 'sraw R', 824: 'srawi R', 854: 'eieio',
    918: 'sthbrx', 922: 'extsh R', 954: 'extsb R', 982: 'icbi', 983: 'stfiwx', 1014: 'dcbz',
}
# aritmeticas com OE (xo de 9 bits, bit OE = (w>>10)&1)
OP31_OE = {8: 'subfc', 10: 'addc', 40: 'subf', 104: 'neg', 136: 'subfe', 138: 'adde', 200: 'subfze', 202: 'addze',
           232: 'subfme', 234: 'addme', 235: 'mullw', 266: 'add', 459: 'divwu', 491: 'divw'}
OP19 = {0: 'mcrf', 16: 'bclr', 33: 'crnor', 50: 'rfi', 129: 'crandc', 150: 'isync', 193: 'crxor', 225: 'crnand',
        257: 'crand', 289: 'creqv', 417: 'crorc', 449: 'cror', 528: 'bcctr'}
# formas A (5 bits, frC em 21-25): nome
FP59 = {18: 'fdivs', 20: 'fsubs', 21: 'fadds', 22: 'fsqrts', 24: 'fres', 25: 'fmuls', 28: 'fmsubs', 29: 'fmadds',
        30: 'fnmsubs', 31: 'fnmadds'}
FP63 = {18: 'fdiv', 20: 'fsub', 21: 'fadd', 22: 'fsqrt', 23: 'fsel', 25: 'fmul', 26: 'frsqrte', 28: 'fmsub',
        29: 'fmadd', 30: 'fnmsub', 31: 'fnmadd'}
FP63X = {0: 'fcmpu', 12: 'frsp', 14: 'fctiw', 15: 'fctiwz', 32: 'fcmpo', 38: 'mtfsb1', 40: 'fneg', 64: 'mcrfs',
         70: 'mtfsb0', 72: 'fmr', 134: 'mtfsfi', 136: 'fnabs', 264: 'fabs', 583: 'mffs', 711: 'mtfsf'}
PS_A = {10: 'ps_sum0', 11: 'ps_sum1', 12: 'ps_muls0', 13: 'ps_muls1', 14: 'ps_madds0', 15: 'ps_madds1', 18: 'ps_div',
        20: 'ps_sub', 21: 'ps_add', 23: 'ps_sel', 24: 'ps_res', 25: 'ps_mul', 26: 'ps_rsqrte', 28: 'ps_msub',
        29: 'ps_madd', 30: 'ps_nmsub', 31: 'ps_nmadd'}
PS_X = {0: 'ps_cmpu0', 32: 'ps_cmpo0', 64: 'ps_cmpu1', 96: 'ps_cmpo1', 40: 'ps_neg', 72: 'ps_mr', 136: 'ps_nabs',
        264: 'ps_abs', 528: 'ps_merge00', 560: 'ps_merge01', 592: 'ps_merge10', 624: 'ps_merge11', 1014: 'dcbz_l',
        6: 'psq_lx', 7: 'psq_stx', 38: 'psq_lux', 39: 'psq_stux'}
# opcodes primarios simples. Rc fixo: andi. andis. addic.
SIMPLE = {3: 'twi', 7: 'mulli', 8: 'subfic', 10: 'cmpli', 11: 'cmpi', 12: 'addic', 13: 'addic.', 14: 'addi',
          15: 'addis', 17: 'sc', 24: 'ori', 25: 'oris', 26: 'xori', 27: 'xoris', 28: 'andi.', 29: 'andis.',
          32: 'lwz', 33: 'lwzu', 34: 'lbz', 35: 'lbzu', 36: 'stw', 37: 'stwu', 38: 'stb', 39: 'stbu', 40: 'lhz',
          41: 'lhzu', 42: 'lha', 43: 'lhau', 44: 'sth', 45: 'sthu', 46: 'lmw', 47: 'stmw', 48: 'lfs', 49: 'lfsu',
          50: 'lfd', 51: 'lfdu', 52: 'stfs', 53: 'stfsu', 54: 'stfd', 55: 'stfdu', 56: 'psq_l', 57: 'psq_lu',
          60: 'psq_st', 61: 'psq_stu'}
RC_OPS = {20: 'rlwimi', 21: 'rlwinm', 23: 'rlwnm'}


class Insn:
    __slots__ = ('addr', 'w', 'mn')
    def __init__(self, addr, w, mn): self.addr, self.w, self.mn = addr, w, mn
    # campos (numeracao PowerPC: bit 0 = MSB)
    @property
    def op(self): return self.w >> 26
    @property
    def rd(self): return (self.w >> 21) & 31          # rD, rS, frD, frS, BO, crfD(<<2), TO
    @property
    def ra(self): return (self.w >> 16) & 31          # rA, frA, BI
    @property
    def rb(self): return (self.w >> 11) & 31          # rB, frB, SH, NB
    @property
    def frc(self): return (self.w >> 6) & 31
    @property
    def simm(self): return sx(self.w, 16)
    @property
    def uimm(self): return self.w & 0xffff
    @property
    def sh(self): return (self.w >> 11) & 31
    @property
    def mb(self): return (self.w >> 6) & 31
    @property
    def me(self): return (self.w >> 1) & 31
    @property
    def rc(self): return self.w & 1
    @property
    def lk(self): return self.w & 1
    @property
    def aa(self): return (self.w >> 1) & 1
    @property
    def bo(self): return (self.w >> 21) & 31
    @property
    def bi(self): return (self.w >> 16) & 31
    @property
    def crfd(self): return (self.w >> 23) & 7
    @property
    def crfs(self): return (self.w >> 18) & 7
    @property
    def spr(self): return ((self.w >> 16) & 31) | (((self.w >> 11) & 31) << 5)   # tambem TBR
    @property
    def crm(self): return (self.w >> 12) & 0xff
    @property
    def ps_w(self): return (self.w >> 15) & 1          # psq_*: W
    @property
    def ps_i(self): return (self.w >> 12) & 7          # psq_*: indice do GQR (formas indexadas: bits 22-24 -> usar ps_ix)
    @property
    def ps_ix(self): return (self.w >> 7) & 7
    @property
    def ps_d(self): return sx(self.w, 12)              # psq_l/st: deslocamento de 12 bits
    @property
    def is_branch(self): return self.mn is not None and self.mn.startswith('b') and self.op in (16, 18, 19)
    def target(self):
        """alvo absoluto de b/bc (None para bclr/bcctr ou nao-desvio)."""
        if self.op == 18:
            li = sx(self.w & 0x03fffffc, 26); return li & 0xffffffff if self.aa else (self.addr + li) & 0xffffffff
        if self.op == 16:
            bd = sx(self.w & 0xfffc, 16); return bd & 0xffffffff if self.aa else (self.addr + bd) & 0xffffffff
        return None
    def __repr__(self): return '<%08x %08x %s>' % (self.addr, self.w, self.mn)


def decode(w, addr=0):
    """Decodifica uma palavra de 32 bits. mn=None se nao reconhecida."""
    op = w >> 26; rc = w & 1; mn = None
    if op in SIMPLE:
        mn = SIMPLE[op]
    elif op == 18:
        mn = 'b' + ('l' if w & 1 else '') + ('a' if (w >> 1) & 1 else '')
    elif op == 16:
        mn = 'bc' + ('l' if w & 1 else '') + ('a' if (w >> 1) & 1 else '')
    elif op in RC_OPS:
        mn = RC_OPS[op] + ('.' if rc else '')
    elif op == 19:
        xo = (w >> 1) & 0x3ff; b = OP19.get(xo)
        if b:
            mn = b + ('l' if (w & 1 and xo in (16, 528)) else '')
    elif op == 31:
        xo = (w >> 1) & 0x3ff
        if xo in OP31:
            s = OP31[xo].split(); mn = s[0] + ('.' if (len(s) > 1 and s[1] == 'R' and rc) else '')
        elif (xo & 0x1ff) in OP31_OE:
            mn = OP31_OE[xo & 0x1ff] + ('o' if (xo & 0x200) else '') + ('.' if rc else '')
    elif op == 59:
        b = FP59.get((w >> 1) & 0x1f)
        if b: mn = b + ('.' if rc else '')
    elif op == 63:
        b = FP63.get((w >> 1) & 0x1f) or FP63X.get((w >> 1) & 0x3ff)
        if b: mn = b + ('.' if rc else '')
    elif op == 4:
        b = PS_A.get((w >> 1) & 0x1f) or PS_X.get((w >> 1) & 0x3ff)
        if b: mn = b + ('.' if (rc and b != 'dcbz_l' and not b.startswith('psq_')) else '')
    return Insn(addr, w, mn)


if __name__ == '__main__':
    for a in sys.argv[1:]:
        i = decode(int(a, 0))
        print('%08x %-10s rd=%d ra=%d rb=%d simm=%d' % (i.w, i.mn, i.rd, i.ra, i.rb, i.simm))
