# Bomberman Jetters (GameCube) - projeto de recomp

Base: **versao JP** (decisao definitiva). O texto em ingles entra depois, na camada do host. A US serve so de referencia de texto/conteudo.
Nenhum codigo ou asset do jogo e distribuido: cada pessoa usa o proprio dump. Distribuicao so de ferramentas e patches (ver .gitignore).

Estado: **Marcos 1 a 5 concluidos** + **2d (FP escalar e paired singles)** (leitor de DOL, leitor de .rel, decodificador PowerPC, descoberta de funcoes, gerador de C++ para inteiros, FP escalar e paired singles). **2e concluido** (os 12 modulos: 8.917 de 8.917 funcoes traduzem, compilam e ligam num binario unico; ver docs/ACHADOS.md). Proximo: Chat 3 (runtime/SDK). Ver PLANO.md e docs/ACHADOS.md.

## Uso (a partir da raiz do repositorio)
    python3 tools/dolinfo.py main.dol out/saida.json
    python3 tools/relinfo.py pasta/*.rel -o out/jp_rel.json
    python3 tools/comparar_indices.py usa_main.dol jap_main.dol [saida.json]
    python3 tools/funcoes.py pasta_dumps out/jp_funcoes.json    # pasta com main.dol e os 11 .rel
    tools/montar.sh pasta_dumps pasta_build                    # gera C++, imagem e compila o runtime (Chat 3)
    python3 tools/gerar_cpp.py pasta_dumps out/exemplo_20.cpp 20  # amostra de C++ (nao versionada)
    python3 tools/censo_gerar.py pasta_dumps out/censo_2e.json    # cobertura do gerador nas 8.917 funcoes + o que o runtime precisa prover
    python3 tools/gerar_tudo.py pasta_dumps pasta_fora_do_repo     # C++ de todos os modulos + despacho (compilar com src/runtime/dispatch.cpp)
    python3 tools/test_gerar_cpp.py                                # teste de semantica (inteiros) vs unicorn (pip install unicorn)
    python3 tools/test_gerar_fp.py                                 # teste de semantica (FP escalar) vs unicorn; SEED=n muda a semente
    python3 tools/test_gerar_sis.py                                # instrucoes de sistema (MSR/SR/SPR/dcbz/nops) vs unicorn; mftb vs modelo
    python3 tools/test_gerar_ps.py                                 # paired singles: ps_* por metade vs unicorn, psq_* vs modelo Python (~2 min)
    python3 tools/ppc.py 0x7c0802a6
    python3 tools/validar_ppc.py jap_main.dol pasta_dos_rel/    # requer binutils-powerpc-linux-gnu (objdump)

Build do C++ gerado: -O2 -frounding-math -ffp-contract=off (e -mfma se o alvo tiver FMA); sem isso o FP nao bate com os testes.

## Achados (detalhes e verificacao em docs/ACHADOS.md)
| | US (main_1.dol) | JP (main.dol) |
|---|---|---|
| Tamanho do DOL | 4.265.472 | 1.078.336 |
| Entry point | 0x80003154 | 0x80003140 |
| Texto principal (T1) | 0x343a00 bytes | 0x0d84e0 bytes |
| Funcoes candidatas (alvos de bl) | 5.203 | 2.277 |
| Dolphin SDK | builds de 2003 | builds de 2002 |

- O codigo de jogo da JP esta em 11 modulos .rel (2.519.088 B de codigo). DOL + .rel = 3.414.576 B, quase igual ao texto da US (3.432.192 B): o DOL da US e, em essencia, tudo ligado estaticamente. A JP NAO e menor; so esta dividida.
- .rel da JP: OSModule v3, ids effect 1, title 2, normal 3, battle 4, bobaru 5, w1..w6 = 6..11; relocacoes simples (ADDR32, ADDR16_LO/HA, REL24).
- Decodificador PPC (tools/ppc.py): 853.633 de 853.644 palavras de codigo da JP com mnemonico identico ao objdump. So mnemonicos foram validados, nao os campos.
- file.bin: 1.159 das 1.211 entradas da JP batem em tamanho/ordem com a US (que tem 1.237). bomj.str so lista nomes .plf.
- O ingles do jogo esta embutido no main.dol da US.

## Roteiro (um chat por frente; prompts em prompts/)
0. [mapeamento JP em andamento] texto, fonte, entradas so da US
1. [feito] leitor de .rel
2. recompilador: 2a decodificador [feito], 2b funcoes [feito], 2c inteiros [feito], 2d FP escalar e paired singles [feito], 2e cola [feito]
3. runtime/SDK  4. GX  5. audio  6. dados e texto  7. integracao  8. localizacao EN
