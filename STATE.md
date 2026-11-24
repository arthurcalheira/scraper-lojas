# Estado

## Objetivo (usuária, 2026-11-23)
O agente dela (OpenBot) acha no VPS o **catálogo completo** de **Renner e Riachuelo** (sem C&A), atualizado **de hora em hora**, sem mexer no scraper. Excluídas: pijama/moda íntima, esportivo, plus size, calçados, acessórios.

## Como está montado
- **VPS principal (Hostinger, 179.236.255.146)** — também roda o OpenBot (usuário `openbot`) e a ferramenta de WhatsApp (Docker `ferramenta-*`, Caddy 80/443; não mexer).
  - `/root/scraper`, cron `0 * * * *` → `deploy/rodar.sh` (flock `/tmp/scraper.lock`, log `logs/cron.log`).
  - Riachuelo coletada aqui (Xvfb, sessão do navegador renovada a cada 100 páginas). Renner baixada de `https://bot-scraper-renner.vlusgm.easypanel.host/`.
  - Saída em **`/srv/catalogo`** (755/644), legível pelo OpenBot.
- **VPS Easypanel (178.104.41.66, painel :3000, projeto `bot`)** — serviço `scraper-renner` coleta a Renner no minuto 45 e serve por HTTP. Fonte: Git SSH do repo (deploy key só leitura). Deploy só pelo painel (a usuária clica).
- **Repo**: github.com/arthurcalheira/scraper-lojas (privado). Commits com `-c user.name=arthurcalheira -c user.email=333101907+arthurcalheira@users.noreply.github.com`.
- `INSTRUCOES_PARA_O_AGENTE.md` = contrato para o OpenBot (com `category` e `seen_at`); já colado no chat para a usuária.

## Achados
- Renner: listagem 403 para o IP da Hostinger; do Easypanel funciona. `No`/`Nao` ignorados; `Nrpp` até 1000; catálogo completo = partir por `RefinementMenu`. Funciona: ~12,4 mil peças/hora.
- Riachuelo: Cloudflare barra a sessão após ~150–186 páginas (sessão nova passa). **Ignora ordenação na URL** e **reembaralha a ordem durante a coleta** (~30 min): numa rodada só 76–85% das peças vêm distintas, pior quanto mais sessões renovadas.

## Situação em 2026-11-23 21:50
- Riachuelo publicada pela última vez às **14:31** (7.544 peças). Rodadas 15h–21h falharam: 15h/16h bloqueio Cloudflare (sessões de 150 pág.); 17h–21h "incompleto" (85% → 78% → 76%).
- Em produção: `--manter-horas 3` (peças vistas nas últimas 3 h completam a rodada; campo `seen_at`) e, desde 21:48, **trava de cobertura 0,7** (commit 883b9f9, no GitHub).
- Esperado: rodada das 22:00 publica ~76–80%; 23:00 e 00:00 completam via `seen_at`.

## Próximo passo
1. Conferir a rodada das 22:00 (cron.log; `riachuelo-feminino.json` com `seen_at`, contagem, `scraped_at`).
2. Se a cobertura acumulada não chegar perto do total (~7,5 mil após exclusões) em 2–3 rodadas: coletar por subcategoria (`/feminino/colecao-feminino/<sub>`, `/feminino/praia`), menos páginas por listagem = menos embaralhamento.
3. Acompanhar bloqueio de IP pela Riachuelo (~370 páginas/hora).
