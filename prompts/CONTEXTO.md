# CONTEXTO COMUM (cole no início de TODO chat)
Projeto: Bomberman Jetters (GameCube), dumps próprios (US e JP). Nada do jogo é distribuído; só ferramentas e patches. Responda em português, direto, economizando tokens. Entregue código testado e um zip no fim. Diga o que NÃO foi verificado.

DECISÃO DE BASE (DEFINITIVA)
- Recompilar a versão JP. O texto em inglês entra depois, na camada do host (não por patch de ISO).
- A US é só referência de texto e conteúdo. Nunca misturar dol/.rel entre versões. Não há plano B com a US.

FATOS VERIFICADOS
- main.dol US: 4.265.472 B, entry 0x80003154, texto T1 0x343a00 B, 5.203 funções candidatas (alvos de bl), SDK Dolphin de 2003.
- main.dol JP: 1.078.336 B, entry 0x80003140, texto T1 0xd84e0 B, 2.277 funções, SDK Dolphin de 2002. Builds bem diferentes.
- Ferramenta pronta: tools/dolinfo.py (lê DOL, seções, bl, strings de SDK). Saídas em out/us.json e out/jp.json.
- Arquivos .c citados nos dois: dvdfs.c, HVQM4PlayerEx.c (vídeo), jobj/dobj/lobj/tobj/pobj/cobj/robj.c, texp.c, video.c, GCN_Mem_Alloc.c.
- file.bin (131 MB na US) é um pacote: o índice (offset, tamanho alinhado a 0x800, tamanho real; 3 u32 BE por entrada) está no main.dol em 0x80389384 (US, 1.237 entradas) e 0x800f47d4 (JP, 1.211). Entradas pequenas começam com "DFS\x01" (provável compressão/embalagem, formato não decifrado).
- Índice de sons do jetters.samp: entrada 6 do file.bin (offset 0x7e000 US, 853 linhas; 0x7e800 JP, 852). Linha de 32 B = 8 u32 BE (idx<<16, offset no .samp, 0, 0x3c<<16|taxa, amostras, w5, w6, offset do bloco de 40 B cujos 32 B finais são coeficientes ADPCM).
- jetters.samp é DSP-ADPCM puro. Vozes de diálogo/cutscene vêm de VOICE/H4M (arquivos .dsp e streams).
- Pasta de arquivos da US: BGM, H4M, TPL, VOICE, battle.rel, bobaru.rel, effect.rel, normal.rel, title.rel, w1.rel, w2.rel, w3.rel, file.bin, jetters.samp, mindsL/R.dsp, opening.bnr, bomj.str, vssver.scc.
- A pasta da JP deve ser conferida no Chat 0 (lista de arquivos ainda não registrada).

ACHADOS DO CHAT 0 (parciais, ver docs/ACHADOS.md)
- bomj.str é idêntico nas duas versões e só lista nomes .plf; não tem texto do jogo.
- Índice do file.bin: 1.159 das 1.211 entradas JP batem com a US em tamanho e ordem; a US tem 26 a mais.
- O main.dol US cita centenas de .cpp de lógica de jogo (battle_*, gimm_*, zako_*...); o JP cita ~60 e tem o carregador de .rel. Confirmado em números: na JP o código de jogo está nos 11 .rel (2.519.088 B); DOL+.rel = 3.414.576 B vs 3.432.192 B do texto da US.
- O inglês do jogo está embutido no main.dol US (201 frases ASCII com 4+ palavras).

FATOS DOS .REL (Chat 1, verificados)
- 11 módulos OSModule v3, ids: effect 1, title 2, normal 3, battle 4, bobaru 5, w1..w6 = 6..11. Uma só seção executável (seção 1) cada.
- Relocações: ADDR32, ADDR16_LO/HA, REL24 + DOLPHIN_SECTION/NOP/END. Ferramenta: tools/relinfo.py, saída em out/jp_rel.json.

A VERIFICAR (Chat 0)
- Quais conteúdos existem só na US (aceito que faltem na JP).
- O texto (bomj.str, strings no DOL ou dentro do file.bin) é localizável e a codificação é identificável (provável Shift-JIS no JP).
- O diálogo EN pode ser mapeado ao JP por ID/posição.
- A fonte do JP não tem glifos latinos suficientes.

CONVENÇÕES
- Repositório: tools/ (scripts), src/ (C++ do recomp), docs/ (achados), out/ (JSON gerado), prompts/ (prompts; prompts antigos em prompts/arquivado/).
- Todo chat atualiza docs/ACHADOS.md com: fato, como foi verificado, o que ficou incerto.
- Dados trocados entre chats: JSON simples e versionado (campo "versao").
- Frentes 1 a 5 trabalham só com arquivos JP.
