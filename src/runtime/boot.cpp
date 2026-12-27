// Chat 3: runtime minimo para EXECUTAR o jogo recompilado: carrega a imagem, prepara a memoria baixa do boot, roda o entry point e diz onde parou.
// Build: tools/montar.sh. Uso: ./jetters imagem.img   (variaveis: JETTERS_TRACE_MMIO=n loga os n primeiros acessos a registradores)
#include "runtime/cpu.h"
#include <cstdio>
#include <cstdlib>
#include <execinfo.h>
#include <vector>
#include <csignal>
#include <unistd.h>
uint8_t* g_mem; uint64_t g_tb = 0;
void f_80003140(Cpu& c);
static Cpu* g_cpu;

static void parar(const char* why, int code);
[[noreturn]] void parar_(const char* why, int code) { parar(why, code); abort(); }
static void parar(const char* why, int code) {
  fprintf(stderr, "\n=== PAROU: %s\n", why);
  if (g_cpu) fprintf(stderr, "r1=%08x lr=%08x ctr=%08x cr=%08x msr=%08x\n", g_cpu->r[1], g_cpu->lr, g_cpu->ctr, g_cpu->cr, g_cpu->msr);
  void* bt[64]; int n = backtrace(bt, 64); fprintf(stderr, "pilha C++ (c++filt mostra f_<endereco do jogo>):\n"); backtrace_symbols_fd(bt, n, 2);
  exit(code);
}
[[noreturn]] void unsupported(Cpu& c, uint32_t a) { char b[96]; snprintf(b, sizeof b, "salto para %08x, que nao e inicio de funcao gerada (ou palavra sem traducao)", a); parar(b, 2); abort(); }
// sc: no jogo so aparece no fim de ICInvalidateRange (f_8007f2bc); o vetor do OS (0x80000C00) so invalida o cache de instrucoes, que nao existe aqui. NAO conferido nos 3 usos: ver ACHADOS.
void syscall_(Cpu&) {}
// rfi: o jogo o usa nos dois lados do idioma RealMode(f) do SDK: f_8008256c faz SRR0=f fisico, SRR1=MSR sem IR/DR, rfi (= chama f); f (Config24MB, f_8008246c) termina com
// SRR0=LR, SRR1=MSR com IR/DR, rfi (= volta ao chamador). Aqui: restaura o MSR e, se SRR0 e inicio de funcao gerada, CHAMA-a; senao e um endereco de retorno e basta retornar
// (o gerado faz `rfi_(c); return;`). So vale para esse idioma; context switch/excecao (outros usos) NAO.
bool func_exists(uint32_t a);
void rt_ctxresume(Cpu& c);
void rfi_(Cpu& c) { if (g_ctxload) rt_ctxresume(c); c.msr = c.spr[27]; uint32_t t = c.spr[26] | 0x80000000u; if (func_exists(t)) call_indirect(c, t); }
void trap_(Cpu& c) { char b[64]; snprintf(b, sizeof b, "trap (tw/twi) com condicao verdadeira, lr=%08x", c.lr); parar(b, 4); }

// ---- MMIO: por enquanto so guarda/devolve valores (sem efeito de hardware) e detecta espera infinita ----
static bool g_dvd_trace = getenv("JETTERS_TRACE_DVD"); static uint8_t g_hw[0x10000], g_aram[0x1000000]; static uint32_t g_csr_s = 0; /* bits de estado do DSPCSR */ static long g_tracen = 0, g_traced = 0; static uint32_t g_last = 0; static long g_rep = 0; static long g_gx = 0; static bool g_pe_fin = false;
static uint32_t hwoff(uint32_t a) { return (a >> 24) == 0xCD ? 0x8000 + (a & 0x7fff) : a & 0xffff; }
static uint32_t pi_intsr();
uint32_t mmio_rd(uint32_t a, int sz) {
  uint32_t o = hwoff(a), v = 0; if (o == 0x3000 && sz == 4) { uint32_t q = pi_intsr(); for (int i = 3; i >= 0; i--) { g_hw[0x3000 + i] = (uint8_t)q; q >>= 8; } }
  if (o == 0x6C08 && sz == 4) { g_tb += 500; uint32_t q = (uint32_t)(g_tb / 843); for (int i = 3; i >= 0; i--) { g_hw[0x6C08 + i] = (uint8_t)q; q >>= 8; } }   // AISCNT: 48 kHz sobre o time base (40,5 MHz)
  for (int i = 0; i < sz; i++) v = v << 8 | g_hw[(o + i) & 0xffff];
  if (o == 0x100A && sz == 2) v = (g_hw[0x100B] & 0xC) | (g_pe_fin ? 2 : 0);   // PE status: bit 1 = finish
  if (o == 0x500A && sz == 2) v |= g_csr_s;
  if (o == 0x5000) g_hw[0x5000] &= 0x7f;                                              // caixa CPU->DSP: o DSP consome na hora (bit 15 = ainda nao lida)
  if (o == 0x5016 && sz == 2) v |= 1;                                               // AR_MODE bit 0: controlador de ARAM pronto (ARInit espera)
  if (o == 0x5006 && sz == 2) g_hw[0x5004] &= 0x7f;                                   // ler a parte baixa da caixa consome a mensagem
  if (g_traced < g_tracen) { g_traced++; fprintf(stderr, "[mmio] rd%d %08x -> %08x\n", sz, a, v); }
  if (a == g_last) { if (++g_rep == 200000) { char b[96]; snprintf(b, sizeof b, "espera infinita lendo o registrador %08x (valor %08x)", a, v); parar(b, 5); } } else { g_last = a; g_rep = 0; }
  return v;
}
void mmio_wr(uint32_t a, int sz, uint32_t v) {
  const uint8_t old500b = g_hw[0x500B], old6003 = g_hw[0x6003];                                 // DSPCSR antes desta escrita
  if (g_traced < g_tracen) { g_traced++; fprintf(stderr, "[mmio] wr%d %08x <- %08x\n", sz, a, v); }
  if (a == 0xCC008000) {                                            // write-gather pipe: o GX (Chat 4) vai consumir; aqui so se procura o BP 'draw done' (61 45 00 00 02) para o PE finish
    static uint64_t win; for (int i = sz - 1; i >= 0; i--) { win = (win << 8 | ((v >> (8 * i)) & 0xff)) & 0xffffffffffull; if (win == 0x6145000002ull) g_pe_fin = true; }   // shortcut: varredura de bytes, pode casar dentro de dados de vertice
    g_gx += sz; return;
  }
  if (a == 0xCC00100A && sz == 2) { g_hw[0x100A] = v >> 8; g_hw[0x100B] = v & 0xC; if (v & 0x20) g_pe_fin = false; return; }   // PE: bit 3 = habilita finish, bit 5 = limpa finish
  uint32_t o = hwoff(a), w = v; for (int i = sz - 1; i >= 0; i--) { g_hw[(o + i) & 0xffff] = (uint8_t)w; w >>= 8; }
  // EXI: toda transferencia (EXICR.TSTART) termina na hora; os dados lidos ficam como estao (zeros = SRAM/RTC vazios)
  if (sz == 4 && (o == 0x680C || o == 0x6820 || o == 0x6834) && (v & 1)) { uint32_t nv = v & ~1u; for (int i = 3; i >= 0; i--) { g_hw[o + i] = (uint8_t)nv; nv >>= 8; } }
  // DSP (emulacao minima, nao conferida no hardware). DSPCSR 0xCC00500A: RES(1) reinicia o DSP, que responde 0x8071FEED na caixa de saida (0xCC005004/6, bit 15 = ha mensagem);
  // bits 0x08/0x20/0x80 (AID/AR/DSP int) sao de estado e 'escreva 1 para limpar'; o resto guarda o escrito. DMA ARAM<->RAM: escrever o controle em 0xCC005028 copia na hora e liga ARINT (0x20).
  if (o == 0x500A && sz == 2) {
    if (v & 1) { g_hw[0x5004] = 0x80; g_hw[0x5005] = 0x71; g_hw[0x5006] = 0xFE; g_hw[0x5007] = 0xED; }
    if (!(v & 4) && (old500b & 4)) { g_hw[0x5004] = 0xDC; g_hw[0x5005] = 0xD1; g_hw[0x5006] = 0; g_hw[0x5007] = 0; g_hw[0x5004] |= 0x80; }   // HALT solto = DSP roda o programa de init e avisa 0xDCD10000 (valor suposto, nao conferido)
    g_csr_s &= ~(v & 0xA8); uint32_t nv = v & ~(0x1u | 0xA8u); g_hw[0x500A] = nv >> 8; g_hw[0x500B] = (uint8_t)nv;
  }
  if ((o == 0x5028 && sz == 4) || (o == 0x502A && sz == 2)) {   // o SDK escreve em meias-palavras: a transferencia parte ao escrever a metade baixa (0x502A)
    v = g_hw[0x5028] << 24 | g_hw[0x5029] << 16 | g_hw[0x502A] << 8 | g_hw[0x502B];
    uint32_t ram = (g_hw[0x5020] << 24 | g_hw[0x5021] << 16 | g_hw[0x5022] << 8 | g_hw[0x5023]) & 0x03FFFFFF, ar = g_hw[0x5024] << 24 | g_hw[0x5025] << 16 | g_hw[0x5026] << 8 | g_hw[0x5027], n = v & 0x3FFFFFFF;
    if (ram + n <= 0x2000000 && ar + n <= sizeof g_aram) { if (v >> 31) memcpy(g_mem + ram, g_aram + ar, n); else memcpy(g_aram + ar, g_mem + ram, n); g_csr_s |= 0x20; }
    else if (ar >= sizeof g_aram) g_csr_s |= 0x20;   // ARInit sonda a ARAM alem de 16 MB para achar expansao: no hardware nao grava; conclui sem copiar
    else fprintf(stderr, "[aviso] DMA ARAM fora da faixa: ram %08x ar %08x n %x\n", ram, ar, n);
  }
  // DSP: fim do boot de tarefa do libdsp = mail 0x80F3D001 seguido do vetor de partida; o DSP "parte" e avisa 0xDCD10000 (INIT) com interrupcao (DSPINT 0x80 -> PI bit 6).
  if (o == 0x5002 && sz == 2) {
    static uint32_t prev; uint32_t m = g_hw[0x5000] << 24 | g_hw[0x5001] << 16 | g_hw[0x5002] << 8 | g_hw[0x5003];
    if (prev == 0x80F3D001u) { g_hw[0x5004] = 0xDC | 0x80; g_hw[0x5005] = 0xD1; g_hw[0x5006] = 0; g_hw[0x5007] = 0; g_csr_s |= 0x80; }
    prev = m;
  }
  // DI (DVD): DISR 0xCC006000 (bits 1/3/5 = mascaras, 2/4/6 = interrupcoes 'escreva 1 para limpar'); comando em 0x6008 (BUF0) 0x600C 0x6010, DMA em 0x6014 (MAR) 0x6018 (LEN), DICR 0x601C bit 0 = TSTART.
  // Todo comando termina na hora com TCINT. Inquiry devolve uma identificacao fixa; leitura de disco ainda nao existe (so avisa).
  if (o == 0x6000 && sz == 4) g_hw[0x6003] = (uint8_t)((v & 0x2a) | (old6003 & 0x54 & ~v));
  if (o == 0x601C && sz == 4 && (v & 1)) {
    auto r32 = [](uint32_t x) { return (uint32_t)(g_hw[x] << 24 | g_hw[x + 1] << 16 | g_hw[x + 2] << 8 | g_hw[x + 3]); };
    uint32_t cmd = r32(0x6008), mar = r32(0x6014) & 0x03ffffff, len = r32(0x6018);
    if (g_dvd_trace) fprintf(stderr, "[dvd] cmd %08x %08x %08x mar %08x len %x\n", cmd, r32(0x600C), r32(0x6010), mar, len);
    if ((cmd >> 24) == 0x12 && mar + 0x20 <= 0x2000000) { memset(g_mem + mar, 0, 0x20); g_mem[mar + 4] = 0x20; g_mem[mar + 5] = 0x02; g_mem[mar + 6] = 0x04; g_mem[mar + 7] = 0x02; }   // rev 0, dev 0, data 0x20020402
    else if ((cmd >> 24) == 0xA8) {                                   // leitura: offset (bytes) = BUF1 << 2, tamanho = BUF2, destino = MAR; arquivo em JETTERS_ISO
      static FILE* iso = getenv("JETTERS_ISO") ? fopen(getenv("JETTERS_ISO"), "rb") : nullptr; uint64_t off = (uint64_t)r32(0x600C) << 2; uint32_t n = r32(0x6010);
      if (!iso) fprintf(stderr, "[aviso] DVD: leitura (offset %llx len %x) sem JETTERS_ISO\n", (unsigned long long)off, n);
      else if (mar + n > 0x2000000) fprintf(stderr, "[aviso] DVD: destino %08x+%x fora da RAM\n", mar, n);
      else { memset(g_mem + mar, 0, n); if (fseeko(iso, off, SEEK_SET) || fread(g_mem + mar, 1, n, iso) != n) fprintf(stderr, "[aviso] DVD: leitura curta (offset %llx len %x)\n", (unsigned long long)off, n); }
    }
    g_hw[0x601F] &= ~1; g_hw[0x6003] |= 0x10; memset(&g_hw[0x6018], 0, 4);   // DILENGTH conta o que faltou: 0 = transferencia completa
  }
  g_last = 0;
}
// PI (0xCC003000 INTSR / +4 INTMR) e VI: o retrace liga o bit 31 dos registradores de interrupcao de display (0x2030..0x203C) que estiverem habilitados (bit 28);
// INTSR bit 8 = VI. Periodo 60 Hz do time base (bus/4 = 40,5 MHz => 675000 ticks). Outras fontes (DSP/AI/EXI/DI/SI) ainda nao geram interrupcao.
static uint64_t g_nextvi = 675000;
static uint32_t pi_intsr() { uint8_t d = g_hw[0x6003]; uint32_t csr = (g_hw[0x500A] << 8 | g_hw[0x500B]) | g_csr_s, r = 0;
  if (((csr & 0x08) && (csr & 0x10)) || ((csr & 0x20) && (csr & 0x40)) || ((csr & 0x80) && (csr & 0x100))) r = 1u << 6;   // DSP (AID/ARAM/DSPINT com mascara)
  if (g_pe_fin && (g_hw[0x100B] & 8)) r |= 1u << 10;   // PE finish habilitado
  if (r) return r | ((d & 0x54) & (d << 1) ? 4u : 0); if ((d & 0x54) & (d << 1)) return 1u << 2; for (int k = 0; k < 4; k++) if ((g_hw[0x2030 + 4 * k] & 0x90) == 0x90) return 1u << 8; return 0; }
void hw_tick(uint64_t tb) { if (tb >= g_nextvi) { g_nextvi = tb + 675000; for (int k = 0; k < 4; k++) if (g_hw[0x2030 + 4 * k] & 0x10) g_hw[0x2030 + 4 * k] |= 0x80; } }
uint32_t hw_irq() { uint32_t m = g_hw[0x3004] << 24 | g_hw[0x3005] << 16 | g_hw[0x3006] << 8 | g_hw[0x3007]; return pi_intsr() & m; }
// ---- fim do MMIO ----

static void w32(uint32_t a, uint32_t v) { g_mem[a & 0x01ffffff] = v >> 24; g_mem[(a & 0x01ffffff) + 1] = v >> 16; g_mem[(a & 0x01ffffff) + 2] = v >> 8; g_mem[(a & 0x01ffffff) + 3] = v; }
static void on_alarm(int) { parar("watchdog de tempo (JETTERS_WATCHDOG): o jogo gira sem acessar hardware", 6); }
int main(int argc, char** argv) {
  if (const char* w = getenv("JETTERS_WATCHDOG")) { signal(SIGALRM, on_alarm); alarm(atoi(w)); }
  if (argc < 2) { fprintf(stderr, "uso: %s imagem.img\n", argv[0]); return 1; }
  g_mem = (uint8_t*)calloc(0x02000000, 1); if (const char* t = getenv("JETTERS_TRACE_MMIO")) g_tracen = atol(t);
  FILE* f = fopen(argv[1], "rb"); if (!f) { perror("imagem"); return 1; }
  uint8_t h[8]; if (fread(h, 1, 4, f) != 4) return 1; uint32_t n = h[0] << 24 | h[1] << 16 | h[2] << 8 | h[3];
  for (uint32_t i = 0; i < n; i++) {
    if (fread(h, 1, 8, f) != 8) return 1; uint32_t a = h[0] << 24 | h[1] << 16 | h[2] << 8 | h[3], l = h[4] << 24 | h[5] << 16 | h[6] << 8 | h[7];
    if ((a & 0x01ffffff) + l > 0x01800000) { fprintf(stderr, "segmento %08x+%x fora da RAM\n", a, l); return 1; }
    if (fread(g_mem + (a & 0x01ffffff), 1, l, f) != l) return 1;
  }
  fclose(f);
  // memoria baixa que o IPL/apploader deixaria (valores do hardware retail NTSC-J; nao conferidos contra um boot real)
  w32(0x80000020, 0x0D15EA5E); w32(0x80000024, 1); w32(0x80000028, 0x01800000); w32(0x8000002C, 1);       // magia, versao, RAM 24 MB, console retail
  w32(0x80000030, 0); w32(0x80000034, 0x81800000); w32(0x800000CC, 0);                                       // arena baixa (o OS calcula) / alta, video NTSC
  w32(0x800000D0, 0x01000000); w32(0x800000EC, 0x81800000); w32(0x800000F8, 162000000); w32(0x800000FC, 486000000);
  static Cpu c; g_cpu = &c; memset(&c, 0, sizeof c); c.msr = 0x2000; c.spr[287] = 0x00083214; c.r[1] = 0x81700000;
  if (const char* ip = getenv("JETTERS_ISO")) {                      // o que o IPL/apploader deixam na memoria: ID do disco, BI2, FST e os ponteiros do OS
    FILE* f = fopen(ip, "rb"); uint8_t h[0x440], bi2[0x2000];
    if (!f || fread(h, 1, sizeof h, f) != sizeof h || fseek(f, 0x440, SEEK_SET) || fread(bi2, 1, sizeof bi2, f) != sizeof bi2) { fprintf(stderr, "JETTERS_ISO ilegivel: %s\n", ip); return 1; }
    auto b32 = [&](int o) { return (uint32_t)(h[o] << 24 | h[o + 1] << 16 | h[o + 2] << 8 | h[o + 3]); };
    uint32_t fo = b32(0x424), fs = b32(0x428), fm = b32(0x42C), bi2a = 0x817FE000u, fst = (bi2a - ((fm + 31) & ~31u)) & ~31u;
    if (fm < fs || fm > 0x400000) { fprintf(stderr, "ISO: tamanho de FST suspeito (%x/%x): nao e uma imagem de GameCube?\n", fs, fm); return 1; }
    memcpy(g_mem + 0, h, 0x20); memcpy(g_mem + (bi2a & 0x1ffffff), bi2, sizeof bi2);
    if (fseeko(f, fo, SEEK_SET) || fread(g_mem + (fst & 0x1ffffff), 1, fs, f) != fs) { fprintf(stderr, "ISO: FST em %x nao lida (arquivo truncado?)\n", fo); return 1; }
    w32(0x80000034, fst); w32(0x80000038, fst); w32(0x8000003C, fm); w32(0x800000F4, bi2a); fclose(f);
    fprintf(stderr, "ISO: id %.6s, FST %x bytes em %08x\n", h, fs, fst);
  }
  fprintf(stderr, "executando f_80003140...\n"); f_80003140(c);
  fprintf(stderr, "retornou do entry point (r3=%08x), bytes no GX FIFO: %ld\n", c.r[3], g_gx); return 0;
}
