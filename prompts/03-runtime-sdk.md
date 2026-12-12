# CHAT 3 - Runtime e funcoes do SDK (JP)
Objetivo: casar por assinatura as funcoes do Dolphin SDK (OS, DVD, PAD, VI, AI, AR/ARQ, DSP, CARD, GX, SI, EXI) no DOL da JP (SDK de 2002; strings de versao em docs/ACHADOS.md) e reimplementa-las em C++ (memoria big-endian, threads/alarmes do OS, leitura de disco virtual, controles). A US (SDK de 2003) so serve de comparacao; nunca misturar codigo.
Entregar: tabela de assinaturas em JSON (endereco -> nome), src/runtime/ com os modulos OS/DVD/PAD/VI, e lista do que ficou sem identificar.
Depende de: Chat 2 (para emitir o C++ e ligar os stubs). Anexar: jap_main.dol, out/jp.json, out/jp_funcoes.json (Chat 2b).
