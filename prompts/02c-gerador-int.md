# CHAT 2c - Gerador de C++ (inteiros e desvios)
Objetivo: traduzir funcoes (out/jp_funcoes.json) para C++ com estado de CPU (r0-r31, cr, lr, ctr, xer) e memoria big-endian.
Escopo: addi/addis/ori/..., carga/store inteiros, rlwinm/rlwimi, cmp*, desvios b/bc/bclr/bcctr, mfspr/mtspr (LR, CTR, XER), cr*.
Exigir: testes de semantica por instrucao (comparar com implementacao de referencia independente, nao so compilar). Cobrir carry/overflow (addc, subfc, addo, srawi), CR0 com Rc, e bc com CTR.
Entregar: tools/gerar_cpp.py, src/runtime/cpu.h, saida de exemplo para 20 funcoes que compila (g++ -fsyntax-only) e passa nos testes.
Incertos: desvios indiretos via bctr (jump tables); chamadas entre modulos.

Cole prompts/CONTEXTO.md antes. Entregue codigo testado e zip. Atualize docs/ACHADOS.md. Diga o que NAO foi verificado.
Anexar sempre: tools/ppc.py, tools/relinfo.py, tools/dolinfo.py, out/jp_rel.json, jap_main.dol e os 11 .rel da JP (jap_rel.rar).
