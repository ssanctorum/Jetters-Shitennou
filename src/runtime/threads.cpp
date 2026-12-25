// Chat 3: threads do SDK (fibras) e interrupcoes (VI retrace, decrementador) para o jogo recompilado.
// O scheduler do proprio jogo roda inalterado; so as primitivas de contexto sao tratadas aqui:
//  - OSSaveContext (f_8007f99c) volta duas vezes: no ponto de chamada vira setjmp (RT_SAVECTX, ver tools/hooks_jp.json);
//  - OSLoadContext (f_8007fa1c) termina em rfi; rfi_ chama rt_ctxresume, que acha o ponto salvo por (SRR0, r1) e salta para ele
//    (outra fibra: swapcontext + longjmp; contexto nunca visto: thread nova, comeca numa fibra nova em SRR0);
//  - interrupcao: em cada mtmsr que liga EE (rt_poll) emula-se o stub de excecao do SDK e chama o handler de 0x80003000+4*vetor.
#include "runtime/cpu.h"
#ifdef JETTERS_MMIO
#include <ucontext.h>
#include <sys/mman.h>
#include <map>
#include <vector>
#include <cstdio>
#include <cstdlib>
[[noreturn]] void parar_(const char* why, int code);
bool func_exists(uint32_t a); void hw_tick(uint64_t tb); uint32_t hw_irq();
bool g_ctxload = false;
struct Fib { ucontext_t uc; char* sp = nullptr; };
static std::vector<Fib*> g_fib; static int g_cur = 0; static Cpu* g_cp;
struct Ent { RtFrame* f; int fiber; };
static std::map<std::pair<uint32_t, uint32_t>, Ent> g_res;   // (SRR0, r1) -> ponto salvo (fibra guardada a parte: o quadro pode ja ter retornado)
static RtFrame* g_pend; static uint32_t g_spc, g_slr; static bool g_trace = getenv("JETTERS_TRACE_THR");
static uint64_t g_dec_dl; static bool g_dec_on;
static void init(Cpu& c) { g_cp = &c; if (g_fib.empty()) g_fib.push_back(new Fib()); }

void rt_save(Cpu& c, RtFrame& f) { init(c); f.saved = c; f.fiber = g_cur; f.save = true; f.k0 = c.lr; f.k1 = c.r[1]; g_res[{f.k0, f.k1}] = {&f, g_cur}; }
static void erase(RtFrame& f) { auto it = g_res.find({f.k0, f.k1}); if (it != g_res.end() && it->second.f == &f) g_res.erase(it); }
void rt_save_done(RtFrame&) {}   // o contexto salvo continua valido enquanto o quadro do chamador (SelectThread) estiver vivo; rt_ctxresume confere
void rt_resumed(Cpu& c, RtFrame& f) { erase(f); c = f.saved; if (f.save) c.r[3] = 1; }

static void go(int target) {                       // suspende a fibra atual e ativa `target`; volta quando alguem reativar esta
  char probe; Fib* me = g_fib[g_cur]; me->sp = &probe; int mi = g_cur; g_cur = target; swapcontext(&me->uc, &g_fib[target]->uc); g_cur = mi;
}
static void tramp() {                              // corpo de uma thread nova: roda a funcao; se voltar, o jogo "retorna" para LR (OSExitThread)
  Cpu& c = *g_cp; uint32_t lr = g_slr; call_indirect(c, g_spc); call_indirect(c, lr); parar_("thread voltou de OSExitThread", 7);
}
void rt_ctxresume(Cpu& c) {
  init(c); g_ctxload = false; uint32_t pc = c.spr[26] | 0x80000000u; char here;
  auto it = g_res.find({c.spr[26], c.r[1]});
  if (g_trace) fprintf(stderr, "[thr] OSLoadContext fibra %d -> srr0 %08x r1 %08x (%s)\n", g_cur, c.spr[26], c.r[1], it != g_res.end() ? "retomada" : "nova");
  if (it == g_res.end()) {
    if (!func_exists(pc)) { char b[96]; snprintf(b, sizeof b, "OSLoadContext para %08x desconhecido", pc); parar_(b, 8); }
    c.msr = c.spr[27]; Fib* n = new Fib(); getcontext(&n->uc); size_t sz = 4 << 20;
    n->uc.uc_stack.ss_sp = mmap(0, sz, PROT_READ | PROT_WRITE, MAP_PRIVATE | MAP_ANONYMOUS | MAP_NORESERVE, -1, 0); n->uc.uc_stack.ss_size = sz; n->uc.uc_link = 0;
    g_spc = pc; g_slr = c.lr; makecontext(&n->uc, tramp, 0); g_fib.push_back(n); go((int)g_fib.size() - 1);
  } else {
    RtFrame* f = it->second.f; int fb = it->second.fiber; char* alive = fb == g_cur ? &here : g_fib[fb]->sp;   // o quadro precisa estar acima do ponto onde a fibra parou
    if ((char*)f <= alive) parar_("OSLoadContext para um quadro que ja retornou", 9);
    if (fb != g_cur) { g_pend = f; go(fb); }   // so volta aqui se esta fibra for reativada por um contexto seu
    else g_pend = f;
  }
  RtFrame* f = g_pend; g_pend = 0; if (!f) parar_("fibra reativada sem destino", 9);
  longjmp(f->jb, 1);
}
// ---- interrupcoes ----
void rt_dec_set(uint32_t v) { g_dec_dl = g_tb + v; g_dec_on = true; }
uint32_t rt_dec_get() { return g_dec_on && g_dec_dl > g_tb ? (uint32_t)(g_dec_dl - g_tb) : 0; }
static void inject(Cpu& c, int vec) {
  uint32_t ctx = rd32(0x800000d4); if (!ctx) return;
  static uint32_t seq; RtFrame f; init(c);
  if (!setjmp(f.jb)) {
    f.saved = c; f.fiber = g_cur; f.save = false; f.k0 = 0x8ff00000u + 4 * (++seq & 0xffff); f.k1 = c.r[1]; g_res[{f.k0, f.k1}] = {&f, g_cur};
    // o que o stub de excecao do SDK (f_8007e0xx..e164) faz antes do handler: salva r0-r2, r4, CR, LR, SRR0/1 no contexto atual e marca EXC (0x1a2 bit 1)
    wr32(ctx, c.r[0]); wr32(ctx + 4, c.r[1]); wr32(ctx + 8, c.r[2]); wr32(ctx + 0x10, c.r[4]); wr32(ctx + 0x80, c.cr); wr32(ctx + 0x84, c.lr);
    wr32(ctx + 0x198, f.k0); wr32(ctx + 0x19c, c.msr); wr16(ctx + 0x1a2, rd16(ctx + 0x1a2) | 2);
    c.spr[26] = f.k0; c.spr[27] = c.msr; c.msr &= ~0x8000u; c.r[3] = vec; c.r[4] = ctx; c.r[5] = c.msr;
    if (g_trace) fprintf(stderr, "[thr] interrupcao vetor %d na fibra %d ctx %08x\n", vec, g_cur, ctx);
    call_indirect(c, rd32(0x80003000u + 4 * vec));
    erase(f); c = f.saved;                         // handler voltou sem OSLoadContext: retoma onde estava
  } else { erase(f); c = f.saved; }
}
void rt_poll(Cpu& c) {
  g_tb += 3000; hw_tick(g_tb);                      // tempo de jogo anda a cada ponto de poll: esperas ociosas precisam enxergar o relogio
  if (g_trace) { static long n; if (++n % 500 == 0) fprintf(stderr, "[thr] poll msr %08x irq %08x tb %llu dec %d\n", c.msr, hw_irq(), (unsigned long long)g_tb, (int)g_dec_on); }
  if (!(c.msr & 0x8000)) return;
  if (hw_irq()) inject(c, 4); else if (g_dec_on && g_tb >= g_dec_dl) { g_dec_on = false; inject(c, 8); }
}
#endif
