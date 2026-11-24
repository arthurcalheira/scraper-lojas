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
- **Rodada das 22:00 passou** (0 falhas, 22:41): Riachuelo 5.526 peças após exclusões (vs 7.544 às 14:31), 100% com categoria/preço/foto, lida pelo usuário `openbot`. 0 mantidas do arquivo anterior (velho demais), como esperado.

- **Rodada das 23:00 passou** (23:42): 5.629 coletadas + só **35** mantidas das 22:00 = 5.664. Logo as peças que escapam são **quase sempre as mesmas** (não é embaralhamento aleatório): o `--manter-horas` não vai completar o catálogo. Faltam ~1.900 em relação às 7.544 das 14:31.

- **2026-11-24 00:00–10:00: toda rodada da Riachuelo estoura 50 min** (código 124). Causa: a Hostinger passou a limitar a CPU do VPS (`sar`: steal ~68% contínuo desde 01:30; antes ~3%). Desde 12:00 do dia 23 a coleta da Riachuelo (Chromium renderizando ~380 páginas/hora) ocupava ~60% da CPU, e de 20:40 a 01:10 o VPS ficou quase sem CPU livre. Atinge também o OpenBot e a ferramenta de WhatsApp. Arquivo da Riachuelo parado em 23:42 (5.664 peças).
- Teste (local, residencial): listagem por cor `?filter_color=<Cor>` — Amarelo 272/272 distintas. Facetas: Cor soma 8.605 de 8.810; Categoria/Sub Categoria/Marca/Gênero só ~7.200.

## Próximo passo
1. Riachuelo PAUSADA no VPS desde 10:20 de 24/11 (linha comentada em `urls.txt`). Reativar só com a coleta leve.
2. Coleta leve: depois de passar pelo Cloudflare, buscar as páginas por `fetch()` dentro do navegador (sem renderizar) e dividir por cor.
2. Se a cobertura acumulada não chegar perto do total (~7,5 mil após exclusões) em 2–3 rodadas: coletar por subcategoria (`/feminino/colecao-feminino/<sub>`, `/feminino/praia`), menos páginas por listagem = menos embaralhamento.
3. Acompanhar bloqueio de IP pela Riachuelo (~370 páginas/hora).
