# CHAT 2 - Recompilador PowerPC (Gekko) -> C++ (nucleo)  [dividido em partes]
Base: JP (DOL + 11 .rel = ~3,4 MB de codigo, 853.644 palavras). Avaliar reaproveitar projetos existentes (static recompilation de GameCube/N64) antes de escrever do zero; nao copiar codigo sem checar licenca.
Partes (um chat por parte; cada prompt lista seus anexos):
- 2a decodificador PPC + paired singles: CONCLUIDO (tools/ppc.py, validado contra objdump; ver docs/ACHADOS.md item 12 a 14).
- 2b prompts/02b-funcoes.md      descoberta de funcoes e relocacoes (12 modulos)
- 2c prompts/02c-gerador-int.md  gerador C++: inteiros e desvios
- 2d prompts/02d-gerador-fp.md   gerador C++: ponto flutuante e paired singles
- 2e prompts/02e-fim.md          cola dos modulos e instrucoes de sistema
Entregar no conjunto: tools/recomp (CLI), testes por instrucao comparando com um interpretador de referencia, relatorio de cobertura.
