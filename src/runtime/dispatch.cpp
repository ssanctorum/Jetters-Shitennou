// call_indirect: despacha um endereco do jogo para a funcao gerada (busca binaria na tabela g_funcs de despacho.cpp, gerada por tools/gerar_tudo.py).
// Endereco que nao e inicio de funcao (meio de funcao, dado, fora da imagem) chama unsupported(): o runtime (Chat 3) decide.
#include "cpu.h"
struct FuncEnt { uint32_t a; void (*f)(Cpu&); };
extern const FuncEnt g_funcs[];
extern const uint32_t g_nfuncs;
void call_indirect(Cpu& c, uint32_t a) {
  uint32_t lo = 0, hi = g_nfuncs;
  while (lo < hi) { uint32_t m = (lo + hi) / 2; if (g_funcs[m].a < a) lo = m + 1; else hi = m; }
  if (lo < g_nfuncs && g_funcs[lo].a == a) g_funcs[lo].f(c); else unsupported(c, a);
}
bool func_exists(uint32_t a) {   // a e inicio de funcao gerada? (usado por rfi_ para distinguir "chama f" de "volta a um endereco de retorno")
  uint32_t lo = 0, hi = g_nfuncs;
  while (lo < hi) { uint32_t m = (lo + hi) / 2; if (g_funcs[m].a < a) lo = m + 1; else hi = m; }
  return lo < g_nfuncs && g_funcs[lo].a == a;
}
