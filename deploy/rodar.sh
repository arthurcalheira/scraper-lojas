#!/usr/bin/env bash
# Roda todas as coletas de urls.txt. Chamado pelo cron de hora em hora.
set -uo pipefail

DIR="$(cd "$(dirname "$0")/.." && pwd)"
cd "$DIR"
mkdir -p saida saida/.tmp logs
source .venv/bin/activate

echo "=== $(date '+%Y-%m-%d %H:%M:%S') início ==="
falhas=0
while IFS= read -r linha; do
  linha="${linha%$'\r'}"
  read -r nome url resto <<< "$linha"
  [[ -z "${nome:-}" || "$nome" == \#* ]] && continue
  echo "--- $nome"
  err="saida/.tmp/$nome.err"
  # xvfb-run: tela virtual, porque a Riachuelo só passa no Cloudflare com navegador visível.
  # O xvfb-run do Ubuntu joga o stderr do programa no stdout; por isso o stdout do scraper
  # é descartado dentro do sh -c e o que sai do xvfb-run são só as mensagens.
  # shellcheck disable=SC2086
  if timeout 20m xvfb-run -a sh -c 'exec python scraper.py "$@" > /dev/null' _ \
      "$url" $resto --format both --output "saida/.tmp/$nome" < /dev/null > "$err" 2>&1; then
    cat "$err"
    # troca atômica: quem lê saida/ nunca pega arquivo pela metade
    mv -f "saida/.tmp/$nome.json" "saida/$nome.json"
    mv -f "saida/.tmp/$nome.txt" "saida/$nome.txt"
    echo "ok: saida/$nome.json"
  else
    rc=$?
    cat "$err"
    motivo="$(grep -E 'ERRO|!' "$err" | tail -1)"
    [[ $rc -eq 124 ]] && motivo="passou de 20 minutos"
    echo "FALHOU: $nome (arquivo anterior mantido) — código $rc — ${motivo:-sem mensagem}"
    falhas=$((falhas + 1))
  fi
done < urls.txt

echo "=== $(date '+%Y-%m-%d %H:%M:%S') fim — $falhas falha(s) ==="
exit "$falhas"
