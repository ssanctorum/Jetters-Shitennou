// Estado da CPU (Gekko, so inteiros) e helpers usados pelo codigo gerado por tools/gerar_cpp.py.
#pragma once
#include <cstdint>
struct Cpu { uint32_t r[32], cr, lr, ctr, xer; };
extern uint8_t* g_mem;                       // RAM; shortcut: sem MMIO/cache, espelho por mascara de 32 MB, trocar no Chat 3
void call_indirect(Cpu& c, uint32_t addr);   // despacho por endereco (bctr/bctrl/bclrl, bla): definido no runtime (Chat 3)
[[noreturn]] void unsupported(Cpu& c, uint32_t word);  // instrucao ainda sem traducao
constexpr uint32_t XER_SO = 0x80000000u, XER_OV = 0x40000000u, XER_CA = 0x20000000u;

inline uint8_t* mp(uint32_t a) { return g_mem + (a & 0x01ffffffu); }
inline uint32_t rd8(uint32_t a)  { return *mp(a); }
inline uint32_t rd16(uint32_t a) { return (uint32_t)mp(a)[0] << 8 | mp(a)[1]; }
inline uint32_t rd32(uint32_t a) { return (uint32_t)mp(a)[0] << 24 | (uint32_t)mp(a)[1] << 16 | (uint32_t)mp(a)[2] << 8 | mp(a)[3]; }
inline void wr8(uint32_t a, uint32_t v)  { *mp(a) = (uint8_t)v; }
inline void wr16(uint32_t a, uint32_t v) { mp(a)[0] = (uint8_t)(v >> 8); mp(a)[1] = (uint8_t)v; }
inline void wr32(uint32_t a, uint32_t v) { mp(a)[0] = (uint8_t)(v >> 24); mp(a)[1] = (uint8_t)(v >> 16); mp(a)[2] = (uint8_t)(v >> 8); mp(a)[3] = (uint8_t)v; }

inline void crf_set(Cpu& c, int f, uint32_t v4) { int s = 28 - 4 * f; c.cr = (c.cr & ~(0xFu << s)) | (v4 << s); }
inline void cr0(Cpu& c, uint32_t v) { int32_t s = (int32_t)v; crf_set(c, 0, (s < 0 ? 8 : s > 0 ? 4 : 2) | ((c.xer & XER_SO) ? 1 : 0)); }
inline void cmp_s(Cpu& c, int f, int32_t a, int32_t b) { crf_set(c, f, (a < b ? 8 : a > b ? 4 : 2) | ((c.xer & XER_SO) ? 1 : 0)); }
inline void cmp_u(Cpu& c, int f, uint32_t a, uint32_t b) { crf_set(c, f, (a < b ? 8 : a > b ? 4 : 2) | ((c.xer & XER_SO) ? 1 : 0)); }
inline uint32_t crb(Cpu& c, int i) { return (c.cr >> (31 - i)) & 1; }
inline void crb_set(Cpu& c, int i, uint32_t v) { c.cr = (c.cr & ~(1u << (31 - i))) | ((v & 1) << (31 - i)); }
inline void set_ca(Cpu& c, bool v) { c.xer = v ? (c.xer | XER_CA) : (c.xer & ~XER_CA); }
inline void set_ov(Cpu& c, bool o) { c.xer = o ? (c.xer | XER_OV | XER_SO) : (c.xer & ~XER_OV); }

// a + b + cin, com CA e OV opcionais (add/sub/neg/addic/subfic usam esta; subf* passam ~a)
inline uint32_t adde(Cpu& c, uint32_t a, uint32_t b, uint32_t cin, bool ca, bool oe) {
  uint64_t t = (uint64_t)a + b + cin; uint32_t r = (uint32_t)t;
  if (ca) set_ca(c, (t >> 32) & 1);
  if (oe) set_ov(c, (((a ^ r) & (b ^ r)) >> 31) & 1);
  return r;
}
inline uint32_t mullw_(Cpu& c, uint32_t a, uint32_t b, bool oe) {
  int64_t p = (int64_t)(int32_t)a * (int32_t)b; if (oe) set_ov(c, p != (int64_t)(int32_t)p); return (uint32_t)p;
}
inline uint32_t mulhw_(uint32_t a, uint32_t b) { return (uint32_t)(((int64_t)(int32_t)a * (int32_t)b) >> 32); }
inline uint32_t mulhwu_(uint32_t a, uint32_t b) { return (uint32_t)(((uint64_t)a * b) >> 32); }
// shortcut: divisao por zero / INT_MIN/-1 e indefinida no hardware; aqui rD=0 e OV=1, nao conferido no Gekko real
inline uint32_t divw_(Cpu& c, uint32_t a, uint32_t b, bool oe) {
  bool bad = b == 0 || ((int32_t)a == INT32_MIN && (int32_t)b == -1); if (oe) set_ov(c, bad);
  return bad ? 0 : (uint32_t)((int32_t)a / (int32_t)b);
}
inline uint32_t divwu_(Cpu& c, uint32_t a, uint32_t b, bool oe) { if (oe) set_ov(c, b == 0); return b ? a / b : 0; }
inline uint32_t slw_(uint32_t a, uint32_t b) { b &= 0x3f; return b >= 32 ? 0 : a << b; }
inline uint32_t srw_(uint32_t a, uint32_t b) { b &= 0x3f; return b >= 32 ? 0 : a >> b; }
inline uint32_t sraw_(Cpu& c, uint32_t a, uint32_t sh) {
  sh &= 0x3f; int32_t s = (int32_t)a;
  if (sh >= 32) { set_ca(c, s < 0); return (uint32_t)(s >> 31); }
  set_ca(c, s < 0 && (a & ((1u << sh) - 1)) != 0); return (uint32_t)(s >> sh);
}
inline uint32_t rotl(uint32_t v, uint32_t n) { n &= 31; return n ? (v << n) | (v >> (32 - n)) : v; }
inline uint32_t cntlzw_(uint32_t a) { return a ? (uint32_t)__builtin_clz(a) : 32; }
// condicao de bc/bclr/bcctr (decrementa CTR se BO[2]=0); BI numerado do bit mais significativo do CR
inline bool cond(Cpu& c, int bo, int bi) {
  if (!(bo & 4)) c.ctr--;
  bool ctr_ok = (bo & 4) || ((c.ctr != 0) != ((bo & 2) != 0));
  bool cnd_ok = (bo & 16) || (crb(c, bi) == (uint32_t)((bo >> 3) & 1));
  return ctr_ok && cnd_ok;
}
