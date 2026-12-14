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
    # Sincronizar fotos do Easypanel (baixadas la com requests, sem bloqueio de CDN)
    fotos_dir="/srv/catalogo/fotos/renner"
    mkdir -p "$fotos_dir"
    manifest="$TMP/$nome.manifest.txt"
    if curl -fsS --max-time 10 -o "$manifest" "$RENNER_URL/fotos-renner-manifest.txt" 2>/dev/null; then
      locais=$(ls "$fotos_dir"/*.jpg 2>/dev/null | xargs -r -I{} basename {} | sort)
      novas=$(comm -23 <(sort "$manifest") <(echo "$locais") | head -5000)
      count=$(echo "$novas" | grep -c . || true)
      if [ "$count" -gt 0 ]; then
        echo "[fotos] renner: $count fotos novas para baixar do Easypanel"
        echo "$novas" | xargs -P4 -I{} curl -fsS --max-time 15 -o "$fotos_dir/{}" "$RENNER_URL/fotos/renner/{}" 2>/dev/null
        baixadas=$(echo "$novas" | while IFS= read -r f; do [ -f "$fotos_dir/$f" ] && echo ok; done | wc -l)
        echo "[fotos] renner: $baixadas/$count baixadas do Easypanel"
      else
        echo "[fotos] renner: fotos em dia"
      fi
    else
      echo "[fotos] renner: manifesto nao disponivel (Easypanel ainda nao gerou fotos?)"
    fi
    rm -f "$manifest"
    # Preencher image_file no JSON com base nas fotos em disco (sem Playwright)
    fotos_json="$TMP/$nome.fotos.json"
    if python scraper.py --set-image-file "$TMP/$nome.json" --pasta-fotos "/srv/catalogo/fotos" > "$fotos_json" 2>"$TMP/$nome.set-image.log"; then
      if python -c 'import json,sys; d=json.load(open(sys.argv[1])); assert d["products"]' "$fotos_json" 2>/dev/null; then
        mv -f "$fotos_json" "$TMP/$nome.json"
        cat "$TMP/$nome.set-image.log"
      else
        echo "[set-image-file] JSON invalido, mantendo original"
      fi
    else
      echo "[set-image-file] falhou (exit $?)"
    fi
    rm -f "$fotos_json" "$TMP/$nome.set-image.log"
    publicar "$nome"
  else
    echo "FALHOU: $nome (arquivo anterior mantido) — download de $RENNER_URL"
    falhas=$((falhas + 1))
  fi
done < urls_renner.txt

# Opcional: manda o catálogo da Riachuelo ao site de fotos (fotos/README.md), que roda no Easypanel e não lê esta pasta.
# Só acontece se existir deploy/fotos.env com FOTOS_URL e FOTOS_TOKEN. Uma falha aqui não conta como falha da coleta.
if [[ -f deploy/fotos.env ]]; then
  # shellcheck disable=SC1091
  source deploy/fotos.env
  if [[ -n "${FOTOS_URL:-}" && -n "${FOTOS_TOKEN:-}" && -f "$SAIDA/riachuelo-feminino.json" ]]; then
    if curl -fsS --max-time 120 -X PUT -H "Authorization: Bearer $FOTOS_TOKEN" -H "Content-Type: application/json" \
        --data-binary "@$SAIDA/riachuelo-feminino.json" -o /dev/null "$FOTOS_URL/api/catalogo/riachuelo-feminino.json"; then
      echo "ok: catálogo da Riachuelo enviado ao site de fotos"
    else
      echo "aviso: não consegui enviar o catálogo da Riachuelo ao site de fotos"
    fi
  fi
fi

echo "=== $(date '+%Y-%m-%d %H:%M:%S') fim — $falhas falha(s) ==="
exit "$falhas"
