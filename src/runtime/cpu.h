// Estado da CPU (Gekko: inteiros + FP escalar) e helpers usados pelo codigo gerado por tools/gerar_cpp.py.
#pragma once
#include <cstdint>
#include <cstring>
#include <cmath>
#include <cfenv>
// f[i] = ps0 (bits de double), p[i] = ps1 (so usado pelos paired singles, Chat 2d-ii). Compilar com -frounding-math -ffp-contract=off.
struct Cpu { uint32_t r[32], cr, lr, ctr, xer; uint64_t f[32], p[32]; uint32_t fpscr, gqr[8], hid2, msr, sr[16], spr[1024]; };
extern uint8_t* g_mem;                       // RAM; shortcut: sem MMIO/cache, espelho por mascara de 32 MB, trocar no Chat 3
void call_indirect(Cpu& c, uint32_t addr);   // despacho por endereco (bctr/bctrl/bclrl, bla): definido no runtime (Chat 3)
[[noreturn]] void unsupported(Cpu& c, uint32_t word);  // instrucao ainda sem traducao
constexpr uint32_t XER_SO = 0x80000000u, XER_OV = 0x40000000u, XER_CA = 0x20000000u;

// Cache travado (L2 locked cache, 16 KB em 0xE0000000): cai em 0x01c00000+ do espelho de 32 MB, faixa que a RAM real (24 MB = ate 0x01800000) nao usa. Sem desvio (cmov).
// o resto e mascarado a 32 MB; o MMIO e roteado a parte (abaixo) so no runtime, senao 0xCC000000 espelharia em 0x0 e corromperia a RAM.
inline uint8_t* mp(uint32_t a) { return g_mem + ((a & 0x01ffffffu) | ((a & 0xf0000000u) == 0xe0000000u ? 0x01c00000u : 0u)); }
// MMIO (0xCC000000-0xCCFFFFFF e 0xCD000000-0xCD00FFFF: registradores do Flipper e write-gather pipe): so com -DJETTERS_MMIO (runtime); os testes por instrucao compilam sem ele.
#ifdef JETTERS_MMIO
uint32_t mmio_rd(uint32_t a, int size);              // definido no runtime (Chat 3)
void mmio_wr(uint32_t a, int size, uint32_t v);
inline bool is_mmio(uint32_t a) { return (a >> 24) == 0xCC || (a >> 16) == 0xCD00; }
#define MMIO_RD(a, n) if (is_mmio(a)) return mmio_rd(a, n);
#define MMIO_WR(a, n, v) if (is_mmio(a)) { mmio_wr(a, n, v); return; }
#else
#define MMIO_RD(a, n)
#define MMIO_WR(a, n, v)
#endif
inline uint32_t rd8(uint32_t a)  { MMIO_RD(a, 1) return *mp(a); }
inline uint32_t rd16(uint32_t a) { MMIO_RD(a, 2) return (uint32_t)mp(a)[0] << 8 | mp(a)[1]; }
inline uint32_t rd32(uint32_t a) { MMIO_RD(a, 4) return (uint32_t)mp(a)[0] << 24 | (uint32_t)mp(a)[1] << 16 | (uint32_t)mp(a)[2] << 8 | mp(a)[3]; }
inline void wr8(uint32_t a, uint32_t v)  { MMIO_WR(a, 1, v) *mp(a) = (uint8_t)v; }
inline void wr16(uint32_t a, uint32_t v) { MMIO_WR(a, 2, v) mp(a)[0] = (uint8_t)(v >> 8); mp(a)[1] = (uint8_t)v; }
inline void wr32(uint32_t a, uint32_t v) { MMIO_WR(a, 4, v) mp(a)[0] = (uint8_t)(v >> 24); mp(a)[1] = (uint8_t)(v >> 16); mp(a)[2] = (uint8_t)(v >> 8); mp(a)[3] = (uint8_t)v; }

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

// ---- FP escalar (Chat 2d) ----
// shortcut: FPSCR guarda so o que o guest escreve (RN, FPCC de fcmp*) mais bits de mtfsf/mtfsb*; as flags de excecao (FX/OX/UX/ZX/XX/VX*)
// NAO sao atualizadas pela aritmetica, entao CR1 (Rc=1) so reflete o que o guest pos la. Upgrade: quando o jogo ler FPSCR/CR1 de FP.
constexpr uint64_t F_SIGN = 0x8000000000000000ull, F_QNAN = 0x7ff8000000000000ull, F_QBIT = 0x0008000000000000ull;
inline double D_(uint64_t u) { double d; memcpy(&d, &u, 8); return d; }
inline uint64_t U_(double d) { uint64_t u; memcpy(&u, &d, 8); return u; }
inline bool isnan_(uint64_t u) { return (u & ~F_SIGN) > 0x7ff0000000000000ull; }
inline void fp_rn(Cpu& c) { static const int m[4] = {FE_TONEAREST, FE_TOWARDZERO, FE_UPWARD, FE_DOWNWARD}; fesetround(m[c.fpscr & 3]); }
inline uint64_t s2d_(uint32_t s) {  // single -> double exato; NaN mantem o payload (sem quietizar)
  if (((s >> 23) & 0xff) == 0xff) return (uint64_t)(s >> 31) << 63 | 0x7ff0000000000000ull | (uint64_t)(s & 0x7fffff) << 29;
  float f; memcpy(&f, &s, 4); return U_((double)f);
}
// stfs: o hardware TRUNCA por bits (sem arredondar; expoente fora de faixa dá a volta; sNaN de payload baixo vira inf). Igual ao QEMU (helper_tosingle) e ao Dolphin; nao conferido em hardware aqui
inline uint32_t d2s_(uint64_t x) {
  uint32_t exp = (uint32_t)(x >> 52) & 0x7ff;
  if (exp > 896 || (x & ~F_SIGN) == 0) return ((uint32_t)(x >> 32) & 0xc0000000u) | ((uint32_t)(x >> 29) & 0x3fffffffu);
  if (exp >= 874) { uint32_t t = 0x80000000u | (uint32_t)((x & 0xfffffffffffffull) >> 21); t >>= (905 - exp); return t | ((uint32_t)(x >> 32) & 0x80000000u); }  // denormal de single
  return (uint32_t)(x >> 32) & 0x80000000u;  // underflow total: +-0
}
inline void ldfs(Cpu& c, int d, uint32_t ea) { c.f[d] = c.p[d] = s2d_(rd32(ea)); }  // INCERTO: duplicar em ps1 segue o 750CL/Dolphin, nao conferido
inline void ldfd(Cpu& c, int d, uint32_t ea) { c.f[d] = (uint64_t)rd32(ea) << 32 | rd32(ea + 4); }
inline void stfs(Cpu& c, int s, uint32_t ea) { wr32(ea, d2s_(c.f[s])); }
inline void stfd(Cpu& c, int s, uint32_t ea) { wr32(ea, (uint32_t)(c.f[s] >> 32)); wr32(ea + 4, (uint32_t)c.f[s]); }
inline uint64_t rsp_(uint64_t a) { return U_((double)(float)D_(a)); }
// prioridade de NaN: primeiro operando NaN vence, quietizado (ordem conferida so contra o QEMU)
inline bool pick_(uint64_t& o, uint64_t a, uint64_t b, uint64_t c3 = 0) {
  if (isnan_(a)) o = a | F_QBIT; else if (isnan_(b)) o = b | F_QBIT; else if (isnan_(c3)) o = c3 | F_QBIT; else return false;
  return true;
}
// Caminho rapido: calcula direto e so olha NaN se o RESULTADO for NaN (NaN em qualquer operando sempre da NaN; entrada nao-NaN so da NaN em operacao invalida: inf-inf, 0*inf, 0/0, inf/inf).
[[gnu::noinline, gnu::cold]] inline uint64_t nan_(uint64_t a, uint64_t b, uint64_t c3, bool s) {
  uint64_t o; if (pick_(o, a, b, c3)) return s ? rsp_(o) : o; return F_QNAN;
}
inline uint64_t fin_(double r, bool s) { return U_(s ? (double)(float)r : r); }  // r nunca e NaN aqui
// Multiplicador do Gekko: nas multiplicacoes de precisao simples frC entra com 24 bits de fracao (descarta os 28 de baixo, arredonda para cima se o 1o descartado e 1). Nao afeta NaN/inf nem frA/frB.
// Fonte: comportamento descrito pelo Dolphin e pela PR 114 do gcn-recomp (conferido por eles contra o Dolphin, NAO contra hardware aqui). Aplicado a fmuls/fmadds/fmsubs/fnmadds/fnmsubs e a todos os ps_mul*/ps_madd*.
inline uint64_t r25_(uint64_t u) { return ((u >> 52) & 0x7ff) == 0x7ff ? u : (u & 0xfffffffff8000000ull) + (u & 0x8000000ull); }
inline uint64_t fadd_(uint64_t a, uint64_t b, bool s) { double r = D_(a) + D_(b); if (__builtin_expect(r != r, 0)) return nan_(a, b, 0, s); return fin_(r, s); }
inline uint64_t fsub_(uint64_t a, uint64_t b, bool s) { double r = D_(a) - D_(b); if (__builtin_expect(r != r, 0)) return nan_(a, b, 0, s); return fin_(r, s); }
inline uint64_t fmul_(uint64_t a, uint64_t c3, bool s) { if (s) c3 = r25_(c3); double r = D_(a) * D_(c3); if (__builtin_expect(r != r, 0)) return nan_(a, c3, 0, s); return fin_(r, s); }
inline uint64_t fdiv_(uint64_t a, uint64_t b, bool s) { double r = D_(a) / D_(b); if (__builtin_expect(r != r, 0)) return nan_(a, b, 0, s); return fin_(r, s); }
// a*c +- b, com negacao opcional do resultado (nmadd/nmsub); shortcut: fma em double e depois float = arredondamento duplo raro em fmadds (o Dolphin faz o mesmo; hardware nao conferido)
inline uint64_t fma_(uint64_t a, uint64_t c3, uint64_t b, bool neg, bool sub, bool s) {
  if (s) c3 = r25_(c3);
  double x = D_(a), y = sub ? -D_(b) : D_(b), cc = D_(c3), r;
  if (neg) {  // negar ANTES de arredondar (conta nos modos RN direcionados)
    r = std::fma(-x, cc, -y);
    if (r == 0) {  // zero EXATO tem o sinal oposto ao do calculo sem negar; zero por underflow mantem o do calculo negado
      feclearexcept(FE_INEXACT); r = std::fma(-x, cc, -y);
      if (r == 0 && !fetestexcept(FE_INEXACT)) r = -std::fma(x, cc, y);
    }
  } else r = std::fma(x, cc, y);
  if (__builtin_expect(r != r, 0)) return nan_(a, b, c3, s);
  return fin_(r, s);
}
inline uint64_t fsel_(uint64_t a, uint64_t b, uint64_t c3) { return D_(a) >= 0.0 ? c3 : b; }
// INCERTO: fres/frsqrte do hardware sao estimativas de tabela (~12 bits); aqui sai o valor exato (igual ao QEMU), o que o jogo costuma refinar com Newton
inline uint64_t fres_(uint64_t a) { if (isnan_(a)) return rsp_(a | F_QBIT); return fin_(1.0 / D_(a), true); }
inline uint64_t frsqrte_(uint64_t a) { if (isnan_(a)) return a | F_QBIT; double x = D_(a); if (x < 0) return F_QNAN; return fin_(1.0 / std::sqrt(x), false); }
inline void fcmp_(Cpu& c, int f, uint64_t a, uint64_t b) {
  double x = D_(a), y = D_(b); uint32_t v = (isnan_(a) || isnan_(b)) ? 1 : x < y ? 8 : x > y ? 4 : 2;
  crf_set(c, f, v); c.fpscr = (c.fpscr & ~0xf000u) | v << 12;
}
inline uint64_t fctiw_(uint64_t a, bool z) {
  int32_t r;
  if (isnan_(a)) r = INT32_MIN;
  else { double t = z ? std::trunc(D_(a)) : std::rint(D_(a)); r = t >= 2147483648.0 ? INT32_MAX : t < -2147483648.0 ? INT32_MIN : (int32_t)t; }
  return 0xfff8000000000000ull | (uint32_t)r;  // bits altos indefinidos no hardware; 0xfff80000 e a convencao do QEMU/Dolphin
}
inline void mtfsf_(Cpu& c, uint32_t fm, uint32_t v) {
  uint32_t m = 0; for (int i = 0; i < 8; i++) if (fm & (0x80 >> i)) m |= 0xfu << (28 - 4 * i);
  c.fpscr = (c.fpscr & ~m) | (v & m); fp_rn(c);
}
inline void mtfsb_(Cpu& c, int bit, int v) { uint32_t m = 0x80000000u >> bit; c.fpscr = v ? (c.fpscr | m) : (c.fpscr & ~m); fp_rn(c); }

// ---- paired singles (Chat 2d-ii) ----
// GQR: ST_TYPE bits 0-2, ST_SCALE 8-13, LD_TYPE 16-18, LD_SCALE 24-29 (escala de 6 bits com sinal). Tipos: 0 float, 4 u8, 5 u16, 6 s8, 7 s16; 1-3 reservados.
inline int sc6_(uint32_t v) { return (int)(v & 0x3f) - ((v & 0x20) ? 64 : 0); }
inline int qsz_(int ty) { return ty == 0 ? 4 : (ty == 4 || ty == 6) ? 1 : (ty == 5 || ty == 7) ? 2 : 0; }
inline uint64_t dq_(uint32_t ea, int ty, int sc) {  // valor = inteiro * 2^-escala (exato)
  switch (ty) {
    case 4: return U_(std::ldexp((double)rd8(ea), -sc));
    case 5: return U_(std::ldexp((double)rd16(ea), -sc));
    case 6: return U_(std::ldexp((double)(int8_t)rd8(ea), -sc));
    case 7: return U_(std::ldexp((double)(int16_t)rd16(ea), -sc));
    default: return s2d_(rd32(ea));
  }
}
inline void psq_l(Cpu& c, int d, uint32_t ea, int w, int i) {
  uint32_t g = c.gqr[i]; int ty = (g >> 16) & 7, sc = sc6_(g >> 24), n = qsz_(ty);
  if (!n) unsupported(c, 0xe0000000u | g);  // tipo reservado: comportamento do hardware desconhecido
  c.f[d] = dq_(ea, ty, sc); c.p[d] = w ? U_(1.0) : dq_(ea + n, ty, sc);
}
// shortcut/INCERTO: NaN quantizado vira o minimo do tipo (o que o cvttss2si + saturacao do x86 daria); o comportamento do hardware nao foi conferido
inline uint32_t q_(uint64_t v, int ty, int sc) {
  double y = (double)(float)D_(v) * std::ldexp(1.0, sc);
  double lo = (ty == 4 || ty == 5) ? 0 : ty == 6 ? -128 : -32768, hi = ty == 4 ? 255 : ty == 5 ? 65535 : ty == 6 ? 127 : 32767;
  if (std::isnan(y)) return (uint32_t)(int32_t)lo;
  y = std::trunc(y); y = y < lo ? lo : y > hi ? hi : y; return (uint32_t)(int32_t)y;
}
inline void psq_st(Cpu& c, int s, uint32_t ea, int w, int i) {
  uint32_t g = c.gqr[i]; int ty = g & 7, sc = sc6_(g >> 8), n = qsz_(ty);
  if (!n) unsupported(c, 0xe0000000u | g);
  for (int k = 0; k < (w ? 1 : 2); k++) {
    uint64_t v = k ? c.p[s] : c.f[s]; uint32_t a = ea + k * n;
    if (ty == 0) wr32(a, d2s_(v)); else if (n == 1) wr8(a, q_(v, ty, sc)); else wr16(a, q_(v, ty, sc));
  }
}

// ---- sistema (Chat 2e) ----
// shortcut: MSR e SR so guardam o valor (sem excecoes, interrupcoes, traducao de endereco); SPRs sem tratamento proprio (HID0, DEC, BATs, DMA, L2CR...) idem via c.spr[].
// Efeitos colaterais (DEC, DMAL, HID0, L2CR...) entram aqui no Chat 3, em mfspr_/mtspr_. PVR (spr 287) precisa ser inicializado pelo runtime.
extern uint64_t g_tb;                  // time base (TBU:TBL); o runtime avanca
void syscall_(Cpu& c);                 // sc: definido no runtime (Chat 3)
void rfi_(Cpu& c);                     // rfi: o runtime restaura MSR/PC de SRR1/SRR0
void trap_(Cpu& c);                    // tw/twi com condicao verdadeira (twui r0,0 = halt); o runtime decide (Chat 3). Pode nao voltar.
inline uint32_t rd32r(uint32_t a) { return __builtin_bswap32(rd32(a)); }
inline uint32_t rd16r(uint32_t a) { return __builtin_bswap16((uint16_t)rd16(a)); }
inline void wr32r(uint32_t a, uint32_t v) { wr32(a, __builtin_bswap32(v)); }
inline void wr16r(uint32_t a, uint32_t v) { wr16(a, __builtin_bswap16((uint16_t)v)); }
inline void dcbz_(uint32_t ea) { memset(mp(ea & ~31u), 0, 32); }
// No runtime (-DJETTERS_MMIO) cada leitura do TBL avanca o time base (o jogo espera por tempo em lacos de OSGetTime); nos testes por instrucao fica parado.
#ifdef JETTERS_MMIO
#define TB_STEP 40
#else
#define TB_STEP 0
#endif
#ifdef JETTERS_MMIO
// ---- threads/interrupcoes do runtime (Chat 3; src/runtime/threads.cpp) ----
#include <csetjmp>
struct RtFrame { jmp_buf jb; Cpu saved; int fiber; bool save; uint32_t k0, k1; };
extern bool g_ctxload;                                  // true logo antes de uma chamada a OSLoadContext (marcado por tools/hooks_jp.json)
void rt_save(Cpu& c, RtFrame& f); void rt_resumed(Cpu& c, RtFrame& f); void rt_save_done(RtFrame& f);
void rt_poll(Cpu& c); void rt_dec_set(uint32_t v); uint32_t rt_dec_get();
// OSSaveContext "retorna duas vezes": o ponto de chamada vira setjmp; rt_ctxresume (via rfi_) faz o longjmp de volta, com r3=1.
#define RT_SAVECTX(c, fn) do { RtFrame jf_; if (!setjmp(jf_.jb)) { rt_save(c, jf_); fn(c); rt_save_done(jf_); } else rt_resumed(c, jf_); } while (0)
inline void mtmsr_(Cpu& c, uint32_t v) { c.msr = v; if (v & 0x8000) rt_poll(c); }
inline void rt_loop_(Cpu& c) { static uint32_t n; if (!(++n & 0x3ff) && (c.msr & 0x8000)) rt_poll(c); }
#define RT_LOOP(c) rt_loop_(c)   // EE ligado = ponto onde uma interrupcao pendente pode entrar
#else
inline void mtmsr_(Cpu& c, uint32_t v) { c.msr = v; }
#define RT_LOOP(c)
#endif
inline uint32_t mfspr_(Cpu& c, int n) {
#ifdef JETTERS_MMIO
  if (n == 22) return rt_dec_get();
#endif
  return n == 268 ? (uint32_t)(g_tb += TB_STEP) : n == 269 ? (uint32_t)(g_tb >> 32) : c.spr[n];
}
inline void mtspr_(Cpu& c, int n, uint32_t v) {
#ifdef JETTERS_MMIO
  if (n == 22) rt_dec_set(v);
#endif
  if (n == 284) g_tb = (g_tb & ~0xffffffffull) | v; else if (n == 285) g_tb = (g_tb & 0xffffffffull) | (uint64_t)v << 32; else c.spr[n] = v;
}
