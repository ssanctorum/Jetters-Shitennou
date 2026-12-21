#!/bin/bash
# Chat 3: gera o C++ dos 12 modulos, a imagem de memoria e compila o runtime. Uso: tools/montar.sh pasta_dumps pasta_build   (pasta_build FORA do repositorio)
set -e; R=$(cd "$(dirname "$0")/.." && pwd); D=$1; B=$2; mkdir -p "$B"
[ -f "$B/decl.h" ] && [ -z "$REGERAR" ] || python3 "$R/tools/gerar_tudo.py" "$D" "$B" >/dev/null
python3 "$R/tools/imagem.py" "$D" "$B/jetters.img"
F="-std=c++17 -O0 -g0 -frounding-math -ffp-contract=off -fno-omit-frame-pointer -DJETTERS_MMIO -I$R/src -I$B"
# incremental: so recompila o que mudou (cpu.h ou decl.h mudando refaz tudo)
for f in "$B"/*.cpp "$R"/src/runtime/*.cpp; do o="$B/$(basename "$f" .cpp).o"; if [ ! -f "$o" ] || [ "$f" -nt "$o" ] || [ "$R/src/runtime/cpu.h" -nt "$o" ] || [ "$B/decl.h" -nt "$o" ]; then echo "$f"; fi; done | xargs -r -P 2 -I{} sh -c "g++ $F -c {} -o $B/\$(basename {} .cpp).o"
g++ -rdynamic "$B"/*.o -o "$B/jetters" && echo "binario: $B/jetters (rode: $B/jetters $B/jetters.img)"
