# CHAT 0 - Mapeamento da JP (uma sessão; a base JP já está decidida)
Objetivo: mapear .rel, texto e fonte da JP e listar o que a US tem a mais. Não escrever recompilador.

STATUS: parcial. Ja feito (docs/ACHADOS.md itens 1 a 11): indices do file.bin comparados, .rel da JP medidos, bomj.str descartado como fonte de texto. Falta: item 3 (onde esta o texto japones), item 5 (fonte) e a listagem das pastas.

Tarefas:
1. Medir os .rel da JP (tamanho, quais o DOL carrega). Comparar as pastas US e JP (lista de arquivos, tamanhos) e as entradas do file.bin (1.237 US vs 1.211 JP). Listar o que existe só na US e só na JP.
2. Explicar por que o main.dol US tem ~4x mais código (bibliotecas extras, debug, conteúdo). Usar out/us.json e out/jp.json.
3. Localizar o texto nas duas versões (bomj.str, strings no DOL, dentro do file.bin). Identificar a codificação (ex.: Shift-JIS no JP) e o formato das tabelas de texto.
4. Avaliar se dá para mapear diálogo JP<->US (por ID, posição ou contagem). Estimar quanto bate e quanto precisaria de tradução própria.
5. Avaliar a fonte: onde fica, formato, se há glifos latinos no JP.
6. Estimar o tamanho do trabalho: código total da JP (DOL + .rel) e o que a US tem a mais.

Entregar: scripts em tools/, relatório em docs/ACHADOS.md (fato, como verificado, incerto), JSON em out/ com os mapas de arquivos e de texto, e zip. Dizer o que NÃO foi verificado.

Anexar: main.dol US e JP, out/us.json e out/jp.json, tools/dolinfo.py, bomj.str de cada versão, listagem das pastas US e JP, file.bin US e JP (completos ou 20 MB iniciais), e o índice de entradas se já estiver extraído.
