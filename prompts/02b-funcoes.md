# CHAT 2b - Descoberta de funcoes e relocacoes (JP, 12 modulos)
Objetivo: mapa de funcoes de DOL + 11 .rel, ja com as relocacoes aplicadas.
1. Carregar cada modulo como imagem (secoes com enderecos). Modulos .rel: escolher base de carga FIXA e documentada (ex.: cada modulo em faixa propria acima do DOL); NAO e o endereco do jogo real, so um endereco de trabalho.
2. Aplicar as relocacoes (ADDR32, ADDR16_LO/HA, REL24, DOLPHIN_SECTION/NOP/END) contra DOL (modulo 0) e entre modulos.
3. Descobrir funcoes: alvos de bl, prolog/epilog de cada .rel, pontos de entrada, tabelas de ponteiros em dados (vtables, jump tables de bctr). Tratar palavras que sao dados no meio do codigo (ex.: 0xb8030000 em 0x800a6038, opcode 0).
4. Saida: out/jp_funcoes.json (versao, modulo, inicio, fim, origem da descoberta) + relatorio de cobertura (palavras de codigo fora de qualquer funcao).
Incertos: simbolos duplicados entre w1..w6 (overlays); como o jogo escolhe o endereco de carga dos .rel.

Cole prompts/CONTEXTO.md antes. Entregue codigo testado e zip. Atualize docs/ACHADOS.md. Diga o que NAO foi verificado.
Anexar sempre: tools/ppc.py, tools/relinfo.py, tools/dolinfo.py, out/jp_rel.json, jap_main.dol e os 11 .rel da JP (jap_rel.rar).
