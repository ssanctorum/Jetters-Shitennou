# ACHADOS - Chat 0 (triagem US vs JP) - PARCIAL

Status: .rel da JP lidos e medidos. Faltam a listagem das pastas e o file.bin (texto e fonte).

## Verificado (nos DOLs e nos jsons enviados)
1. out/us.json e out/jp.json batem com a saida atual do dolinfo.py (regenerados e comparados). Funcoes: JP 2.277, US 5.203.
2. bomj.str e identico (byte a byte) nas duas versoes: so lista os .plf (c:\effect.plf ... w6.plf). NAO contem texto do jogo.
3. Indice do file.bin lido do DOL: US 1.237 entradas (fim 134.164.480 B), JP 1.211 (fim 132.380.672 B), ambos contiguos e monotonicos.
   1.159 das 1.211 entradas da JP tem o mesmo tamanho (alinhado + real) que uma entrada da US, na mesma ordem. Difere em 32 blocos
   (18 substituicoes, 14 insercoes so na US): US 4,0 MB vs JP 2,2 MB nesses blocos. Inclui as entradas 4 a 6 (onde fica o indice de sons).
   => os dados sao quase os mesmos; a US so tem entradas a mais. (Tamanho igual NAO prova conteudo igual.)
4. O DOL da US tem centenas de nomes .cpp de logica de jogo (battle_*, gimm_*, mech_*, zako_*, bobarudera_*, bmini_*, oyabin_*...).
   O DOL da JP tem so ~60 (task, flow, file, screen, sound, stream, memcard, eff_*...). Os dois citam /normal.rel, /battle.rel, /bobaru.rel,
   /title.rel, /effect.rel e /w1 a /w6.rel. A JP tambem tem as mensagens do carregador ("[CodeBank] rel sync", "relOffset", OSLink).
5. Texto em ingles: o DOL da US tem frases de jogo/debug em ASCII (ex.: dialogos de cutscene como "Are you OK? White Bomber?",
   "Shall we start?", e mensagens de debug). 201 frases ASCII com 4+ palavras na US contra 24 na JP.
6. Texto em japones: a heuristica Shift-JIS achou 285 trechos na JP e 72 na US, mas a maioria e ruido de dados binarios. NAO ha prova
   de texto japones legivel no DOL da JP. Provavel que viva nos .rel ou no file.bin (nao verificado).

## Chat 1 - .rel da JP (verificado em jap_rel.rar, 11 arquivos)
7. Os 11 .rel sao OSModule versao 3 (cabecalho com align/bss_align/fix_size). IDs: effect 1, title 2, normal 3, battle 4, bobaru 5, w1..w6 = 6..11.
   Todos tem 17 ou 18 secoes e UMA unica secao executavel (secao 1 = .text). Prolog/epilog na secao 1.
8. Codigo (secao 1) por modulo, em bytes: normal 757.304 | battle 585.548 | w3 250.284 | w2 217.992 | w1 178.844 | w5 173.996 |
   w4 142.628 | bobaru 90.956 | w6 51.788 | effect 46.712 | title 23.036. TOTAL dos .rel = 2.519.088 B.
9. Soma JP: DOL (T0+T1 = 895.488 B) + .rel (2.519.088 B) = 3.414.576 B. O texto da US (T0+T1) tem 3.432.192 B. Diferenca de 17.616 B (0,5%).
   => HIPOTESE FORTE (confirma a do item 4): o DOL da US e, em essência, o DOL + todos os .rel ligados estaticamente. Mesma ordem de grandeza
   de codigo; a JP NAO e "4x menor". Nao verificado instrucao a instrucao: sao builds diferentes (SDK 2002 vs 2003).
10. Relocacoes (so tipos simples): ADDR32, ADDR16_LO/HA (pares), REL24 (chamadas bl), mais DOLPHIN_SECTION/NOP/END. NAO ha ADDR14/REL14 nos modulos.
    Cada import termina em DOLPHIN_END (conferido: todos fecham). Totais por modulo estao em out/jp_rel.json.
11. Modulos importam uns dos outros: o normal.rel (id 3) tem relocacoes contra effect, w1..w6 e o DOL (modulo 0); w1..w6 importam do DOL e de si.
    Ou seja, os mundos sao overlays que o normal.rel referencia, e o DOL e a base comum.

## Chat 2a - decodificador PowerPC (tools/ppc.py), VERIFICADO
12. Censo do codigo JP (DOL + 11 .rel = 853.644 palavras): 156 combinacoes (opcode, xo) distintas; addi, lwz, stw, b/bl, bc = ~60%;
    FP (lfs/stfs/fp59/fp63) ~12%; paired singles (op 4/56/57/60/61) 5.988 palavras = 0,7%.
13. tools/ppc.py decodifica todas elas (inclui Gekko). Validado contra powerpc-linux-gnu-objdump (-M raw, -m powerpc:750) em TODAS as palavras:
    853.633 de 853.644 com mnemonico identico (99,999%). Diferencas (11 palavras):
    - 8x mftb: meu decodificador aceita, objdump (perfil 750) nao. mftb existe no Gekko; sem problema esperado (nao conferido em hardware).
    - 2x lmw em 0x800a6038 e 0x800a6068 (0xb8030000, lmw r0,0(r3)): forma invalida (rA dentro do intervalo carregado). Provavelmente dado no meio do codigo.
    - 1x bc aceito so por mim. NAO examinado.
14. Validacao e SO de mnemonico. Os CAMPOS (rd, ra, simm, sh/mb/me, spr, bo/bi, psq_*) foram escritos pela especificacao mas NAO conferidos um a um
    contra o objdump. O gerador de C++ (2c) deve incluir testes de semantica.

## Chat 2b - imagem, relocacoes e funcoes (tools/funcoes.py, out/jp_funcoes.json)
15. Imagem de trabalho: DOL no endereco real; os 11 .rel empacotados em sequencia a partir de 0x80200000 (ordem dos ids, alinhamento do cabecalho, bss no fim de cada um).
    NAO sao os enderecos do jogo. Tudo cabe em +-32 MB, entao todo REL24 entre modulos e codificavel (verificado: nenhum estouro).
16. Relocacoes aplicadas: 93.542 (ADDR32 6.864 | ADDR16_LO 25.423 | ADDR16_HA 25.423 | REL24 35.832), sem tipo desconhecido e sem erro. Semantica seguida: offset += rec.offset;
    DOLPHIN_SECTION troca a secao e zera o offset; modulo 0 usa o addend como endereco absoluto; imports de todos os modulos aplicados ao mesmo tempo (overlays w1..w6 ficam em faixas separadas).
    NAO conferida contra o OSLink real nem em hardware.
17. Funcoes: 8.917 (DOL 3.100 | effect 181 | title 43 | normal 1.906 | battle 1.499 | bobaru 222 | w1 378 | w2 406 | w3 530 | w4 259 | w5 321 | w6 72).
    Origens: alvos de bl (inclui entre modulos, ja relocados), entry/prolog/epilog/unresolved de cada .rel, ponteiros em dados cujo alvo comeca com prologo, saltos "tail" e lacunas que comecam com prologo.
    Prologo = mflr r0, stwu r1,-n(r1), rlwinm r11,r1,0,27,31 (pilha alinhada, funcoes com psq) ou blr isolado. Fim da funcao: blr/b incondicional/bctr depois do maior alvo de desvio para frente;
    para na proxima raiz; jump table de bctr estima o fim pelos ponteiros em dados proximos (<= 0x1000).
18. Cobertura: 853.644 palavras de codigo, 6.514 (0,76%) fora de funcao. Dessas, 1.997 sao a string "Metrowerks Target Resident Kernel" no texto 0 do DOL (dado no meio do codigo),
    e 1.636 sao padding (0/nop) no DOL. O resto (~2.900 palavras) sao trechos sem entrada (provavel codigo morto sem prologo reconhecivel) - nao examinados.
19. Autoteste (roda sempre): nenhuma sobreposicao entre funcoes; dos 57.668 bl, so 1 cai fora de inicio de funcao: bla 0x60 em 0x8007e0c8 (chamada absoluta a memoria baixa, fora da imagem).
20. 419 funcoes tem 1 palavra (blr). Maior funcao: 4.094 palavras em 0x80054448.
Nao verificado: nao ha verdade de referencia (sem mapa de simbolos); inicio/fim sao heuristicos. Ponteiros em dados e jump tables sao a parte mais fragil (pode haver funcao faltando ou fim errado).
Ainda aberto: duplicatas entre w1..w6; como o jogo escolhe o endereco de carga dos .rel; os ~2.900 trechos sem entrada.

## Chat 2c - gerador de C++ (inteiros e desvios): src/runtime/cpu.h, tools/gerar_cpp.py, tools/test_gerar_cpp.py
21. Escopo traduzido: addi/addis/addic(.)/subfic/mulli, ori/oris/xori/xoris/andi./andis., add/addc/adde/addze/addme/subf/subfc/subfe/subfze/subfme/neg com OE e Rc, mullw/mulhw/mulhwu/divw/divwu,
    logicas, slw/srw/sraw/srawi/cntlzw/extsb/extsh, rlwinm/rlwimi/rlwnm, cmp*/cmpi/cmpli, lwz/lbz/lhz/lha e stw/stb/sth (com u e indexadas), lmw/stmw, mfspr/mtspr (XER, LR, CTR), mfcr/mtcrf, mcrf,
    operacoes de CR, b/bc/bclr/bcctr (com LK/AA). Funcao C++ por funcao do jogo: `void f_<endereco>(Cpu&)`, desvios internos por goto/label, chamadas por `f_<alvo>(c)`.
22. Cobertura sobre as 8.917 funcoes do 2b: 733.737 de 847.130 palavras (86,61%) traduzidas; 6.234 funcoes 100% suportadas. O que falta e so ponto flutuante e paired singles (lfs, stfs, lfd, fsubs, fmuls, psq_l/st...): escopo do 2d.
23. VERIFICADO por teste diferencial: tools/test_gerar_cpp.py roda cada instrucao no C++ gerado e no unicorn 2.1.4 (QEMU PPC32) com estados aleatorios e valores de borda.
    5.136 casos, 0 falhas (r0-r31, CR, LR, CTR, XER SO/OV/CA e memoria; bc/CTR so compara se desvia e o CTR). Mutacoes propositais do cpu.h (CA, sentido do CTR, escrita de 16 bits, SO no CR) foram detectadas.
    O XER do unicorn tem leitura/escrita crua (nao passa pelos campos SO/OV/CA do QEMU): o teste entra/sai com o XER por mtspr/mfspr.
24. Amostra: `python3 tools/gerar_cpp.py pasta_dumps out/exemplo_20.cpp 20` gera 20 funcoes do DOL que passam em g++ -fsyntax-only -Wall. O .cpp gerado NAO vai pro repo (derivado do codigo do jogo; .gitignore).
Nao verificado: o unicorn e QEMU generico, nao Gekko real (diferencas esperadas so em casos indefinidos); divw/divwu com divisor zero e INT_MIN/-1 sao indefinidos no hardware (aqui rD=0, OV=1) e ficaram fora do teste;
    mapeamento de memoria e so uma mascara de 32 MB sem MMIO/cache (shortcut, Chat 3); bcctr/bctrl/bclrl/bla usam call_indirect() ainda sem implementacao; bctr de jump table sai da funcao em vez de saltar dentro dela (INCERTO, marcado no codigo);
    lwbrx/stwbrx, mftb, sync/isync/dcbz etc. nao traduzidos (caem em "sem traducao"); desvios para dentro de outro modulo dependem da tabela de enderecos de carga (aberto desde o 2b).

## Chat 3 - primeira execucao (src/runtime/boot.cpp, tools/imagem.py, tools/montar.sh)
Como rodar: `tools/montar.sh pasta_dumps pasta_build` (pasta_build FORA do repo; `REGERAR=1` regera o C++) e depois `pasta_build/jetters pasta_build/jetters.img` (vars: JETTERS_TRACE_MMIO=n, JETTERS_WATCHDOG=segundos).
1. O jogo recompilado EXECUTA: o entry point f_80003140 roda o boot do SDK (OSInit) ate o inicio do jogo (f_80047468 -> f_80047074 -> f_800d2c7c -> f_8008bb78 -> agendador de threads).
2. Imagem de memoria (tools/imagem.py): DOL + 11 .rel ja relocados nos enderecos de trabalho do 2b, num arquivo unico (dado do jogo: nunca vai pro repo).
3. MMIO roteado so com -DJETTERS_MMIO (0xCC000000-0xCCFFFFFF e 0xCD00xxxx): sem isso 0xCC00xxxx espelharia em 0x00xxxx e corromperia a RAM. Os testes por instrucao compilam sem a flag e continuam passando (5200+480+FP+PS, 0 falhas).
4. Hardware emulado so no minimo para o boot passar (NADA disso foi conferido contra hardware real; os valores marcados "suposto" sao palpite):
   - EXI: toda transferencia termina na hora (TSTART zera), dados lidos = zeros (SRAM/RTC vazios).
   - DSP: RES no DSPCSR reinicia e a caixa de saida passa a ter 0x8071FEED; ler a parte baixa consome; DMA ARAM<->RAM em 0xCC005028 copia na hora e liga ARINT (0x20); soltar HALT faz o DSP "responder" 0xDCD10000 (valor SUPOSTO).
   - Time base: cada leitura do TBL avanca 40 ticks (o jogo espera tempo em lacos de OSGetTime). So no runtime.
   - Memoria baixa (0x80000020..0x800000FC): magia de boot, 24 MB, clock de barramento 162 MHz / CPU 486 MHz, NTSC. Sem cabecalho de disco (game id etc.).
5. sc = no-op (aparece so no fim de ICInvalidateRange). rfi: idioma RealMode(f) do SDK: "restaura MSR e chama SRR0 se for inicio de funcao; senao e um retorno". NAO vale para troca de contexto/excecao (outros usos de rfi).
6. Correcoes no 2b encontradas ao rodar (jp_funcoes.json: 8.917 -> 9.084 funcoes; fora de funcao 0,99%): enderecos de codigo montados por lis+addi/ori ate 16 instrucoes depois (origem 'constante'; ex. Config24MB, so chamada via RealMode), ponteiros em dados para funcao folha sem prologo (isolados, depois de blr/b; origem 'ponteiro') e todo desvio b/bc que sai da funcao vira inicio de funcao (origem 'tail'; sem isso o gerador emitia chamada para funcao sem definicao e o link falhava).
   Efeito colateral: o censo e o teste de despacho do 2e citam 8.917; os numeros mudaram, nao refeitos.
7. PARADA ATUAL: o jogo gira em f_80084470 (agendador de threads do SDK, chamado por f_80085088/f_8008bb78) sem acessar hardware. O jogo usa OSThread com troca de contexto (OSSaveContext/OSLoadContext, rfi, mtmsr), que o modelo C++ (uma pilha so) nao suporta. Decisao de arquitetura pendente: (a) threads do jogo como threads/ucontext do host com handoff explicito no agendador, ou (b) reimplementar a API de threads do SDK (OSCreateThread/OSResumeThread/OSSleepThread/OSYieldThread...) por cima de fibras. Tambem falta interrupcao de VI (retrace) e temporizadores (alarmes) para o jogo avancar.
Nao verificado: nenhum dos comportamentos de hardware acima; o loop de f_80084470 nao foi lido (so localizado pela pilha).

## Implicacoes para o plano
- O recompilador pode ligar todos os modulos num unico programa (como a US ja faz), resolvendo as relocacoes na hora em que gera o C++.
  Isso dispensa emular OSLink/OSUnlink, mas e DECISAO a confirmar no Chat 2: os modulos w1..w6 podem ter simbolos duplicados entre si
  (overlays que nunca coexistem), o que exigiria tratar cada um num espaco de nomes separado.
- O tamanho do trabalho de recompilacao e igual ao da US, nao 4x menor. Chat 2 e 3 continuam sendo o gargalo.

## Ainda NAO verificado
- Enderecos de carga dos .rel (o DOL os aloca em runtime; falta achar como o codigo escolhe onde carregar).
- Se ha codigo duplicado entre os w1..w6.
- Mapa de simbolos: .rel de jogo nao trazem nomes de funcao; so os .cpp aparecem como strings de assert.

## Interpretacao (Chat 0, anterior aos .rel) (hipotese, NAO verificada)
- O DOL da US e ~4x maior provavelmente porque inclui codigo de jogo que na JP fica nos .rel. Se for isso, a vantagem
  "JP e 4x menor" do plano v2 desaparece: o codigo total da JP = DOL (0,9 MB) + .rel, e pode ser comparavel ao da US.
- Na JP o recompilador precisaria tratar os .rel (carregamento e relocacao) = Chat 1. A US pode dispensar isso, mas so se os .rel da US
  forem de fato nao usados (ela ainda cita os nomes, e a string OSLink nao aparece).
- O texto em ingles ja esta pronto e embutido no DOL da US.

## Incerto / falta verificar
- Tamanho e conteudo dos .rel (US e JP) e quais a US realmente carrega.
- Onde esta o texto japones da JP e sua codificacao; formato das tabelas de texto.
- Fonte (glifos latinos na JP).
- Se as 26 entradas a mais da US sao conteudo de jogo ou extras (logo Majesco, mindsL/R.dsp, debug).

## Decisao
Base JP DEFINITIVA (decisao do usuario). Codigo total da JP medido (item 9): ~3,4 MB, igual ao da US. Chats 2 e 3 sao o gargalo, como previsto.


## Chat 2d-i - gerador de C++ para FP escalar (2026-12-11)
Feito: lfs/lfd/stfs/stfd (+u, +x), stfiwx, fadd/fsub/fmul/fdiv (+s), fmadd/fmsub/fnmadd/fnmsub (+s), fsel, fres, frsqrte, fcmpu/fcmpo, frsp, fctiw/fctiwz,
fneg/fabs/fnabs/fmr, mffs, mtfsf, mtfsfi, mtfsb0/1; Rc=1 (CR1). Runtime em src/runtime/cpu.h (Cpu ganhou f[32], p[32] = ps1, fpscr; compilar com -frounding-math -ffp-contract=off).
Teste: tools/test_gerar_fp.py, 10.052 casos por semente (inclui +-0, inf, NaN/sNaN, denormais, limites de single/int32, RN 0..3) contra o unicorn; 13 sementes, 0 falhas. tools/test_gerar_cpp.py (inteiros) segue verde (5.136 casos).
Achados do teste (o oraculo e o QEMU):
- stfs NAO arredonda: o hardware trunca por bits (expoente fora de faixa da a volta, sNaN de payload baixo vira inf, underflow total vira +-0). Igual a helper_tosingle do QEMU e ao ConvertToSingle do Dolphin.
- fnmadd/fnmsub: o negado entra ANTES de arredondar (conta em RN direcionado); zero exato tem sinal oposto ao do calculo sem negar; zero por underflow nao.
- fres com NaN: o payload e truncado para o tamanho de single.
Nao verificado / divergencias conhecidas:
- O unicorn e QEMU generico, nao Gekko real; nada foi conferido em hardware.
- fctiw/fctiwz com overflow POSITIVO: o QEMU devolve 0x80000000; o gerador devolve 0x7fffffff (arquitetura/Dolphin). Teste aceita so esse caso. Bits altos de fctiw/mffs sao indefinidos (usado 0xfff80000).
- fres/frsqrte: o hardware usa estimativa de tabela (~12 bits); aqui sai o valor exato (igual ao QEMU), entao NAO bate bit a bit com o hardware. O teste so prova que bate com o QEMU.
- FPSCR: so RN e FPCC (fcmp*) e o que mtfsf/mtfsb escrevem; flags de excecao (FX/OX/UX/ZX/XX/VX*) NAO sao atualizadas pela aritmetica, logo CR1 com Rc=1 so reflete o que o guest escreveu. O teste mascara CR1 nos casos Rc=1 em que o QEMU levanta excecao (2.447 casos por semente, medido).
- fmuls/fmadds: o arredondamento de frC a 25 bits foi implementado no 2e (ver la). fmadds faz fma em double e depois float (arredondamento duplo raro; o Dolphin faz igual, hardware nao conferido).
- Prioridade de NaN entre operandos (A, B, C) bate com o QEMU; nao conferida em hardware. lfs duplica o valor em ps1 (segue o 750CL/Dolphin; nao testavel no unicorn).
- Nao traduzidos: mcrfs, fsqrt (nao existe no Gekko), paired singles (op 4, psq_*; Chat 2d-ii, precisa de modelo de referencia proprio porque o unicorn nao tem ps_*), dcbz_l.


## Chat 2d-ii - paired singles (2026-12-11)
Feito: ps_add/sub/mul/div, ps_madd/msub/nmadd/nmsub, ps_muls0/1, ps_madds0/1, ps_sum0/1, ps_sel, ps_res, ps_rsqrte, ps_neg/abs/nabs/mr, ps_merge00/01/10/11, ps_cmpu0/o0/u1/o1 (+Rc);
psq_l/psq_lu/psq_st/psq_stu e psq_lx/lux/stx/stux (GQR: tipos float, u8, u16, s8, s16, escala de 6 bits com sinal; W=1 le/grava so ps0, ps1 = 1.0 no load). mfspr/mtspr de GQR0-7 e HID2 (registrador simples).
Teste: tools/test_gerar_ps.py, 14.420 casos por semente, 4 sementes, 0 falhas. Checagem de sanidade: trocar trunc por round na quantizacao faz o teste falhar (42 casos).
Como foi testado (importa para o quanto confiar):
- ps_* aritmeticos: cada metade vs o unicorn rodando a instrucao ESCALAR equivalente sobre os operandos da metade. A parte numerica tem oraculo independente; o ROTEAMENTO das metades (sum, merge, muls/madds 0/1, sel) e o modelo do proprio teste = minha leitura da spec, sem emulador independente.
- psq_*: modelo de referencia em Python escrito por mim; so o tipo float usa o stfs do unicorn como oraculo. Prova consistencia com a minha leitura, nao com o hardware.
Nao verificado / incerto:
- Nada foi conferido em Gekko real (o unicorn nao tem ps_*).
- Tipos de GQR reservados (1-3): o gerador chama unsupported() (hardware desconhecido). NaN em quantizacao inteira: convencao minha (vira o minimo do tipo), nao conferida.
- ps_res/ps_rsqrte: valor exato, nao a estimativa de tabela do hardware (igual ao fres/frsqrte do 2d-i); ps_rsqrte com RN != 0 e psq_* com RN != 0 nao testados.
- HID2.PSE/LSQE nao sao modelados: no hardware, ps_*/psq_* com isso desligado seriam instrucao ilegal; aqui executam sempre.
- (resolvido no 2e) As ops FP escalares de precisao simples passaram a preencher ps1, como o Dolphin (Fill).
- dcbz_l e mcrfs nao traduzidos. Sem os dumps JP, o gerador ainda nao rodou sobre o codigo real do jogo (a contagem de funcoes 100% suportadas nao foi medida).


## Chat 2e (parcial) - instrucoes de sistema e decisao de ligacao (2026-12-12)
Sem os dumps JP nao foi possivel o item central do 2e (rodar o gerador nos 12 modulos e listar o que nao traduz). Feito o que nao depende deles.
### Decisao: ligar TUDO estaticamente, um endereco unico por modulo (provisoria)
- Base: out/jp_funcoes.json (2b) ja atribui a cada um dos 12 modulos um endereco de trabalho proprio e sem sobreposicao (rel_base 0x80200000). Tamanho residente se todos estiverem carregados: 3.329.485 B (3,2 MB;
  codigo 2.519.088 + dados + bss), pequeno frente a RAM (24 MB) e igual em ordem de grandeza ao que a US ja faz no DOL. Nomes f_<endereco> ficam unicos, entao simbolos duplicados entre w1..w6 nao colidem.
- O jogo carrega os .rel em runtime (mensagens "[CodeBank] rel sync"/OSLink no DOL JP). O OSLink/OSUnlink do jogo vira um stub do host (Chat 3): marca o modulo como ativo, chama o _prolog e devolve os enderecos de trabalho.
- Contra overlays reais: exigiria call_indirect() saber qual modulo esta no endereco; o custo (3,2 MB) nao justifica.
- NAO verificado (depende dos dumps/Chat 3): se o jogo le enderecos de secao do OSModuleInfo ou escolhe o buffer de carga e depois usa ponteiros por ele (o stub teria de devolver os de trabalho); se o OSLink do jogo
  RESETA .data/.bss do modulo a cada recarga (overlays reiniciam estado: o host teria de recarregar a imagem de dados do .rel em cada OSLink); como os modulos chamam o DOL (relocacoes 'unres'/imports).
### Instrucoes traduzidas
lwbrx/lhbrx/stwbrx/sthbrx; sync, eieio, isync, dcbf/dcbi/dcbst/dcbt/dcbtst/icbi (no-op); dcbz (zera 32 B alinhados); mfmsr/mtmsr; mfsr/mtsr/mfsrin/mtsrin; mftb; mfspr/mtspr de QUALQUER SPR (os que nao tinham tratamento
vao para c.spr[], TBL/TBU para g_tb); sc e rfi chamam syscall_(c) / rfi_(c) (ganchos do runtime, Chat 3). Cpu ganhou msr, sr[16], spr[1024].
Testes: tools/test_gerar_sis.py, 208 casos por semente, 4 sementes, 0 falhas; unicorn como oraculo para MSR/SR/SPRG/SRR/dcbz/nops, modelo proprio para mftb e escrita de TBL/TBU (o relogio do unicorn e real).
tools/test_gerar_cpp.py agora cobre tambem os byte-reversed: 5.200 casos, 0 falhas. Sanidade: encurtar o dcbz e errar o shift do TBU faz o teste falhar (20 e 8 casos). Regressao: fp 10.052, ps 14.420, 0 falhas.
### Nao verificado / aberto
- MSR/SR so guardam valor: sem excecoes, interrupcoes, EE/PR/IR/DR/POW/LE (o teste evita PR/IR/DR/LE/POW/ILE porque mudam o modo do unicorn).
- SPRs com efeito colateral do Gekko (HID0, DEC, DMAL/DMAU/WPAR, L2CR, BATs, MMCR/PMC) so guardam valor; o PVR (287) precisa ser inicializado pelo runtime. Efeitos entram em mfspr_/mtspr_ no Chat 3.
- (resolvido, ver abaixo) dcbz_l e o cache travado: mp() agora separa 0xE0000000 da RAM.
- (resolvido na conclusao do 2e, abaixo) lwarx/stwcx., mcrfs, mcrxr, lsw*/stsw*, tlbie: o jogo NAO as usa (0 ocorrencias nos 12 modulos); tw/twi foi traduzido.
- (medido na conclusao do 2e, abaixo) cobertura dos 12 modulos.

### Chat 2e (continuacao) - compatibilidade com o hardware e desempenho (2026-12-12)
Criterio pedido: maior compatibilidade com o Gekko real e codigo rapido. Referencias de comportamento: Dolphin (Interpreter_FloatingPoint.cpp) e a PR 114 do gcn-recomp. NENHUMA foi conferida contra hardware aqui; os testes usam o unicorn (QEMU) como oraculo independente onde ele serve.
Feito:
- Cache travado (16 KB em 0xE0000000): mp() agora o manda para 0x01c00000+ do espelho de 32 MB (faixa que a RAM de 24 MB nao usa), sem desvio (cmov). dcbz_l traduzido (zera 32 B). Teste: escrever em 0xE00000xx nao aparece em 0x000000xx;
  dcbz_l zera so a linha de 32 B. Sem o mapeamento o teste falha (16 casos).
- Multiplicador de precisao simples: frC entra com 24 bits de fracao (descarta os 28 de baixo, arredonda para cima se o 1o descartado e 1; NaN/inf intactos). Vale para fmuls/fmadds/fmsubs/fnmadds/fnmsubs e todos os ps_mul*/ps_madd*.
  Atencao: o Dolphin (interpretador) aplica so no fmuls; a PR do gcn-recomp (com base no Cemu) e o JIT do Dolphin aplicam a todas as multiplicacoes single. Segui a regra ampla. Se um jogo divergir em fmadds, este e o primeiro suspeito.
- ps1: fadds/fsubs/fmuls/fdivs/fmadds/fmsubs/fnmadds/fnmsubs/fres/frsp preenchem ps0 e ps1 (Dolphin: Fill); frsqrte e as ops de precisao dupla so ps0. Antes o teste nem olhava ps1; agora confere.
- Desempenho (microbenchmark, -O2): fadds 1,8 -> 0,83 ns (2,1x), fmuls 1,7 -> 1,12 ns (1,5x, ja com o arredondamento extra), fnmadds 84 -> 2,6 ns (32x: o feclearexcept saiu do caminho comum), fdiv e fmadds iguais.
  Como: o resultado e calculado direto e NaN so e tratado se o RESULTADO for NaN (equivalente: NaN em operando sempre da NaN). Flags de build recomendadas: -O2 -frounding-math -ffp-contract=off, e -mfma quando o alvo tiver FMA (fmadds 2,0 -> 1,5 ns; resultado identico).
Testes (todos 0 falhas): fp 10.052 casos x 7 sementes, ps 14.420, inteiros 5.200, sistema 224. Mutacoes que o teste pega: tirar r25 de fmul_ (16 casos), de fma_ (34), truncar em vez de arredondar (38), tirar o Fill de ps1 (3.572).
Continua NAO resolvido:
- fres/frsqrte/ps_res/ps_rsqrte: o hardware usa estimativa por tabela (2 tabelas de 32 entradas no 750); aqui sai o valor exato. NAO consegui uma fonte primaria das tabelas (o espelho do Dolphin caiu em verificacao anti-robo e o arquivo do Cemu
  nao foi encontrado) e nao escrevi valores de memoria. Para fechar: enviar o link do arquivo com as tabelas (Cemu ou Dolphin FloatUtils.cpp). Licencas: Cemu e MPL-2.0 e Dolphin e GPL-2.0+; decidir a licenca do repo antes de copiar dados deles.
- MMIO: 0xCC000000 ainda espelha em 0x0 e corromperia a RAM. Roteamento no Chat 3 (precisa de ganchos por acesso, nao so de mascara).
- Flags de excecao do FPSCR e o modo nao-IEEE (NI, que zera denormais) nao sao modelados: modelar custa um fetestexcept por operacao e so importa se o jogo ler FPSCR/CR1 de FP.


## Chat 2e (conclusao) - gerador nos 12 modulos, ligacao e saltos indiretos (2026-12-13)
Dumps recebidos (main.dol + 11 .rel da JP) e usados fora do repositorio (/home/claude/dumps_jp; o .gitignore ja bloqueia *.dol/*.rel).
### Os dumps sao os que o repo ja tinha extraido
Rodando dolinfo, relinfo e funcoes sobre eles: out/jp.json e out/jp_funcoes.json saem IDENTICOS aos versionados (8.917 funcoes, 853.644 palavras de codigo) e out/jp_rel.json identico exceto o campo 'arquivo' (caminho).
NAO verificado: hash/CRC contra um dump de referencia (o repo nao registra hash); so que concordam com o que o repo ja havia lido.
### Cobertura do gerador (tools/censo_gerar.py -> out/censo_2e.json)
- 8.917 de 8.917 funcoes (100%) e 847.130 de 847.130 palavras tem traducao; nenhuma sai como unsupported(). Antes do tw/twi eram 8.915: as 2 palavras faltantes eram `twui r0,0` (trap incondicional, TO=31) em main 0x800a5fc0 e 0x800a5fd0.
- tw/twi traduzidos (condicao completa de TO; gancho trap_(c)). tools/test_gerar_sis.py: 480 casos (256 de trap: 32 valores de TO x operandos de borda; o oraculo e a excecao do unicorn), 0 falhas; trocar < por > faz 43 falhar, signed no lugar de unsigned faz 19 falhar.
- "Traduz" quer dizer que gen() devolve codigo para a palavra; a correcao semantica segue coberta so pelos testes por instrucao (unicorn/modelos), nao por execucao do jogo.
### Ligacao estatica: compila, liga e a tabela de despacho valida (tools/gerar_tudo.py)
- Gera decl.h, um .cpp por modulo e despacho.cpp (tabela endereco->funcao). C++ total ~48 MB (main 12,5 MB, normal 10,5, battle 8,3...); fica FORA do repositorio.
- Os 12 modulos + despacho compilam com g++ -std=c++17 -frounding-math -ffp-contract=off: 0 erros e 0 avisos (-fsyntax-only em ~10 s; objetos -O0 em ~50 s com 2 nucleos). Plantei um erro numa copia para confirmar que a checagem de fato le o arquivo.
- Link com ganchos minimos (g_mem, g_tb, unsupported, syscall_, rfi_, trap_) + src/runtime/dispatch.cpp: binario de 28 MB, 0 simbolos indefinidos, 0 duplicados. Teste do despacho: 8.917 entradas, ordenadas, sem duplicata, nao nulas, alinhadas; a busca binaria acha cada funcao na propria posicao.
- Chamadas diretas entre modulos: 0 apontam para um endereco que nao seja inicio de funcao conhecida (todas resolvem).
### Saltos indiretos
- 1.198 chamadas indiretas (bctrl etc.) -> call_indirect(c, alvo) -> busca binaria em g_funcs. Alvo que nao e inicio de funcao chama unsupported(c, alvo) (o runtime decide; NAO sei se acontece).
- 259 bctr sem link: 255 sao tabelas de salto do CodeWarrior (lis/addi + lwzx + mtctr + bctr, 6 a 116 entradas, todas dentro da propria funcao) e viram `switch (ctr) { case <alvo>: goto L_<alvo>; ... default: call_indirect(c, ctr); return; }`.
  Os 4 restantes ficam como call_indirect(c, ctr); return; (chamada por ponteiro em cauda?): main 0x800a740c, 0x800be230, 0x800c2748, 0x800d9224 (nao investigados).
- Limites: a tabela termina na primeira entrada fora da funcao (nao uso o cmplwi do limite): curta demais -> o alvo cai no default; longa demais -> sobram cases que nunca ocorrem. Nenhuma tabela foi EXECUTADA; so a deteccao e a compilacao foram verificadas.
### O que o runtime (Chat 3) precisa prover (de out/censo_2e.json, em palavras de codigo)
call_indirect 1.457 (feito, dispatch.cpp) | psq_l 2.815 e psq_st 2.876 (feitos; o jogo usa paired singles pesado) | sc 3 | rfi 5 | tw/twi 2 | mfmsr/mtmsr 34 | mfsr/mtsr 32 | dcbz 0 | lwarx/stwcx. etc. 0.
SPRs: 64 lidos e 61 escritos, varrendo faixas inteiras (528-543 BATs, 952-959 contadores, 976-982, 1008-1023); parece uma rotina de diagnostico do SDK. Tudo cai em c.spr[] (so valor). Os que EXIGEM efeito no Chat 3:
DEC (22, escrita), TB (268/269 leitura, 284/285 escrita), HID0 (1008), L2CR (1017), WPAR/DMAU/DMAL (921/922/923), SRR0/1 (26/27), DSISR/DAR (18/19), PVR (287, inicializar).
### Ainda aberto
- Execucao: nada foi RODADO (nao ha runtime/MMIO/GX ainda); a ligacao so foi provada por compilacao e link. O 0xCC000000 (MMIO) continua espelhando em 0x0 (Chat 3).
- 6.514 palavras (0,76%) estao fora de qualquer funcao (lacunas, literais, tabelas); se algum salto cair ali, nao ha codigo gerado.
- A decisao de ligacao estatica segue provisoria (OSLink/OSUnlink e reset de .data/.bss por recarga, ver acima): so se confirma com o runtime.

## Chat 3 - threads e interrupcoes (fibras)
1. O scheduler do SDK roda inalterado. `f_80084470` = SelectThread, `f_80085088` = OSSleepThread, `f_8007f99c` = OSSaveContext (1 unico ponto de chamada, 0x80084570), `f_8007fa1c` = OSLoadContext (10 chamadas). `f_8007fe84` nao tem chamador direto (nao tratado). 0x800a4774/0x800a49a4 sao MetroTRK (debugger), ignorados.
2. `tools/hooks_jp.json` lista esses enderecos; `gerar_tudo.py` reescreve as chamadas: OSSaveContext vira `RT_SAVECTX` (setjmp no ponto de chamada) e OSLoadContext ganha `g_ctxload = true`. `rfi_` chama `rt_ctxresume` (src/runtime/threads.cpp): acha o ponto salvo por (SRR0, r1); contexto desconhecido = thread nova numa fibra nova (ucontext, pilha 4 MB), que ao retornar "volta" para LR (OSExitThread). Registradores (inclusive FP) vem de uma copia inteira da Cpu guardada no salvamento, entao a troca lazy de FPU do SDK nao e necessaria.
3. Interrupcao: `mtmsr` que liga EE e todo desvio para tras (`RT_LOOP`, a cada 1024) chamam `rt_poll`. Ele avanca o time base, levanta o retrace VI a 60 Hz (675000 ticks) e, se (INTSR & INTMR) ou o DEC vencido, emula o stub de excecao do SDK (salva r0-2, r4, CR, LR, SRR0/1 no contexto 0x800000D4, marca EXC) e chama o handler de 0x80003000+4*vetor (4 = externa, 8 = decrementador). O retorno do handler e um OSLoadContext no mesmo contexto, resolvido pela mesma tabela.
4. Hardware novo: PI INTSR/INTMR (so VI), AR_MODE bit 0 sempre ligado, AISCNT crescente (48 kHz), caixa CPU->DSP consumida na hora.
5. Resultado: o jogo passa OSInit, GXInit, VIInit, ARInit e AIInit e roda o handler de retrace. Para agora em `f_8007c088` (DVDInit), esperando um comando do DVD (inquiry) terminar: falta o DI (0xCC006000) e a imagem de disco.
6. Nao conferido: valores do DSP, ordem dos retraces (todos os DI habilitados levantam juntos), OSExitThread, nenhuma thread nova criada ainda (so a fibra 0 rodou), `RT_LOOP` assume que desvio para tras e ponto seguro.

## Chat 3 - DVD (DI)
1. DI emulado em src/runtime/boot.cpp: DISR 0xCC006000 (mascaras bits 1/3/5, interrupcoes 2/4/6 limpas escrevendo 1), comando em 0x6008..0x6010, DMA em 0x6014/0x6018, DICR 0x601C bit 0 = TSTART. Todo comando termina na hora com TCINT e DILENGTH = 0 (o driver le DILENGTH como "bytes que faltaram": 0x20 fazia repetir o inquiry sem fim). INTSR bit 2 = DI. Inquiry (0x12) devolve identificacao fixa (rev 0, dev 0, data 0x20020402 - valor inventado, nao conferido). `JETTERS_TRACE_DVD=1` loga os comandos.
2. CORRECAO: a espera em f_8007c088 NAO era do DVD. `f_8009178c` e o DSPAddTask do libdsp (envia mails 0x80F3A001.. e termina em 0x80F3D001 + vetor 0x0010) e `f_8007befc` e o callback de INIT da tarefa. O inquiry de DVD completa normalmente (cb f_8007da70).
3. DSP: depois do mail 0x80F3D001 + vetor, o runtime responde 0xDCD10000 e liga DSPINT (CSR 0x80, PI INTSR bit 6 com mascara). Com isso o init callback roda e o jogo passa para o motor de audio.
4. CORRECAO 2: o laco em f_8007b420 era o ARAM DMA (ARQ), nao o DSP: o SDK escreve 0xCC005020..502A em meias-palavras de 16 bits e o DMA parte ao escrever 0x502A (antes so tratava escrita de 32 bits em 0x5028). ARInit tambem sonda a ARAM alem de 16 MB (ar = 0x1000000): no hardware nao grava; o runtime conclui sem copiar.
5. Primeira thread criada pelo jogo (srr0 0x8002f334, fibra 1) rodou e trocou de contexto corretamente (OSLoadContext 'nova' e 'retomada' exercitados).
6. Para agora em f_800800fc = OSPanic("font.cpp", 399, "ROM font is available in boot ROM ver 0.8 or later.") chamado de f_80011128, e o laco `b .` de f_8007d790 e a parada do panic (msr EE desligado). Causa: f_80080b1c (carregador de fonte do SDK) le o ROM do IPL por EXI (CS dispositivo 1; comando = offset << 6, ex. 0x07ff8000; DMA de 0x100 bytes; offsets perto de 0x1AFF00/0x1FCF00) e confere o cabecalho 'Yay0'. O EXI do runtime so completa transferencias, nao tem dados de ROM. Precisa do IPL do proprio usuario (dump do console; nao distribuivel, fica fora do repo) ou de uma fonte substituta.
7. Nao conferido: leitor de disco (JETTERS_ISO) ainda sem uso; o jogo nao pediu nenhuma leitura de DVD ate aqui.

## Chat 3 - fonte, vtable, GX finish, FST
1. `tools/hooks_jp.json` ganhou `stub`: `f_80080b1c` (carregador de fonte do ROM do IPL) devolve 1 sem ler nada. Fonte vazia: so para explorar o boot, texto nao vai aparecer. IPL real (JETTERS_IPL) nao implementado.
2. Salto indireto para 0x8000b678 (folha `li r0,0; sth; blr` num vtable, sem prologo): a heuristica `isolado` recusa porque o vizinho no vtable aponta perto (parece tabela de salto). Relaxar a regra criou +2621 falsas funcoes (alvos de tabela de salto) e foi revertido. Agora `tools/raizes_jp.json` lista raizes manuais (origem 'manual'); funcoes 9085, fora de funcao 0.99%. Novas folhas assim vao aparecer em execucao e entram nessa lista.
3. GXWaitDrawDone: a thread principal dormia esperando PE finish. Runtime: varre o write-gather pipe por `61 45 00 00 02` (BP draw done; atalho, pode casar dentro de dados de vertice), liga PE status bit 1 (0xCC00100A), INTSR bit 10 se bit 3 (habilita) estiver ligado; escrever bit 5 limpa.
4. DMA de ARAM com tamanho 0x2830020 (ram 0x40a300, ar 0x6dbd00) apareceu uma vez e foi ignorada com aviso; origem nao investigada (pode ser consequencia de FST ausente).
5. Parada atual: OSPanic("dvdfs.c", DVDReadAsync(): specified area is out of the file), do DVDOpen sem arquivo. O boot simulado agora carrega o que o IPL/apploader deixam: ID do disco em 0x80000000, BI2 em 0x817FE000 (0x800000F4), FST logo abaixo (0x80000034/38/3C), lidos de JETTERS_ISO (header 0x424/0x428/0x42C). So testado com ISO sintetico.
