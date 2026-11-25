#!/usr/bin/env bash
# Roda todas as coletas de urls.txt. Chamado pelo cron de hora em hora.
set -uo pipefail

DIR="$(cd "$(dirname "$0")/.." && pwd)"
cd "$DIR"
# Fora de /root (que é 700) para o OpenBot, que roda como outro usuário, conseguir ler.
SAIDA="${SAIDA:-/srv/catalogo}"
TMP="$SAIDA/.tmp"
mkdir -p "$TMP" logs
chmod 755 "$SAIDA"
umask 022
source .venv/bin/activate

publicar() {  # troca atômica: quem lê $SAIDA nunca pega arquivo pela metade
  mv -f "$TMP/$1.json" "$SAIDA/$1.json"
  mv -f "$TMP/$1.txt" "$SAIDA/$1.txt"
  echo "ok: $SAIDA/$1.json"
}

echo "=== $(date '+%Y-%m-%d %H:%M:%S') início ==="
falhas=0
while IFS= read -r linha; do
  linha="${linha%$'\r'}"
  read -r nome url resto <<< "$linha"
  [[ -z "${nome:-}" || "$nome" == \#* ]] && continue
  echo "--- $nome"
  err="$TMP/$nome.err"
  # xvfb-run: tela virtual, porque a Riachuelo só passa no Cloudflare com navegador visível.
  # O xvfb-run do Ubuntu joga o stderr do programa no stdout; por isso o stdout do scraper
  # é descartado dentro do sh -c e o que sai do xvfb-run são só as mensagens.
  # shellcheck disable=SC2086
  if timeout 50m xvfb-run -a sh -c 'exec python scraper.py "$@" > /dev/null' _ \
      "$url" $resto --format both --output "$TMP/$nome" < /dev/null > "$err" 2>&1; then
    cat "$err"
    publicar "$nome"
  else
    rc=$?
    cat "$err"
    motivo="$(grep -E 'ERRO|!' "$err" | tail -1)"
    [[ $rc -eq 124 ]] && motivo="passou de 50 minutos"
    echo "FALHOU: $nome (arquivo anterior mantido) — código $rc — ${motivo:-sem mensagem}"
    falhas=$((falhas + 1))
  fi
done < urls.txt

# A Renner bloqueia a listagem para o IP deste VPS: ela é coletada pelo serviço
# scraper-renner no Easypanel (servico_renner.py, minuto 45) e baixada daqui.
RENNER_URL="${RENNER_URL:-https://bot-scraper-renner.vlusgm.easypanel.host}"
while IFS= read -r linha; do
  linha="${linha%$'\r'}"
  read -r nome _ <<< "$linha"
  [[ -z "${nome:-}" || "$nome" == \#* ]] && continue
  echo "--- $nome (baixado do Easypanel)"
  if curl -fsS --max-time 60 -o "$TMP/$nome.json" "$RENNER_URL/$nome.json" \
      && curl -fsS --max-time 60 -o "$TMP/$nome.txt" "$RENNER_URL/$nome.txt" \
      && python -c 'import json,sys; d=json.load(open(sys.argv[1])); assert d["products"]' "$TMP/$nome.json"; then
    # Baixar fotos via Playwright (os CDNs bloqueiam requests do IP deste VPS)
    fotos_json="$TMP/$nome.fotos.json"
    fotos_err="$TMP/$nome.fotos.err"
    if timeout 15m xvfb-run -a sh -c \
        'exec python scraper.py --fotos-json "$1" --pasta-fotos "$2" --foto-timeout 600 --foto-pausa 0.5 > "$3"' _ \
        "$TMP/$nome.json" "/srv/catalogo/fotos" "$fotos_json" \
        > "$fotos_err" 2>&1 < /dev/null; then
      cat "$fotos_err"
      if python -c 'import json,sys; d=json.load(open(sys.argv[1])); assert d["products"]' "$fotos_json" 2>/dev/null; then
        mv -f "$fotos_json" "$TMP/$nome.json"
        echo "ok: fotos de $nome"
      else
        echo "aviso: JSON de fotos invalido; publicando $nome sem image_file"
      fi
    else
      cat "$fotos_err" 2>/dev/null
      echo "aviso: fotos de $nome falharam; publicando sem image_file"
    fi
    rm -f "$fotos_json" "$fotos_err"
    publicar "$nome"
  else
    echo "FALHOU: $nome (arquivo anterior mantido) — download de $RENNER_URL"
    falhas=$((falhas + 1))
  fi
done < urls_renner.txt

echo "=== $(date '+%Y-%m-%d %H:%M:%S') fim — $falhas falha(s) ==="
exit "$falhas"
