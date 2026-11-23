# Estado

## Objetivo (usuária, 2026-11-23)
O agente dela (OpenBot) precisa achar no VPS o **catálogo completo** de **Renner, C&A e Riachuelo** em arquivos prontos, sem mexer no scraper.

## Como está montado (funcionando desde 2026-11-23 11:44)
- **VPS principal (Hostinger, 179.236.255.146)** — também roda o OpenBot (usuário `openbot`, processo no host) e a ferramenta de WhatsApp (Docker `ferramenta-*`, Caddy em 80/443; não mexer).
  - `/root/scraper`, cron `0 * * * *` → `deploy/rodar.sh` (flock `/tmp/scraper.lock`, log `logs/cron.log`).
  - Riachuelo coletada aqui (Xvfb). Renner baixada de `https://bot-scraper-renner.vlusgm.easypanel.host/`.
  - Saída em **`/srv/catalogo`** (755/644), legível pelo OpenBot (`/root` é 700). `/root/scraper/saida` ficou obsoleta.
- **VPS Easypanel (178.104.41.66, painel :3000, projeto `bot`)** — serviço `scraper-renner` (Dockerfile + `servico_renner.py`), coleta a Renner no minuto 45 e serve por HTTP. Fonte: Git SSH `git@github.com:arthurcalheira/scraper-lojas.git` (deploy key só leitura). Deploy só pelo painel (cliques em Deploy são bloqueados para o Claude; usuária clica).
  - Sem SSH no host do Easypanel (usuária não lembra a senha root; não é necessário).
- **Repo**: github.com/arthurcalheira/scraper-lojas (privado). Commits com `-c user.name=arthurcalheira -c user.email=333101907+arthurcalheira@users.noreply.github.com` (não há identidade git global; não alterar config).
- `INSTRUCOES_PARA_O_AGENTE.md` aponta para `/srv/catalogo` (testado como usuário `openbot`: 96 produtos).

## Achados importantes
- Renner: listagem bloqueada (403) para o IP da Hostinger, intermitente (passou 21/11 04:03). Do Easypanel funciona.
- Renner: **paginação `No`/`Nao` é ignorada** (devolve sempre os mesmos itens, apesar de `firstRecNum` mudar). `Nrpp` vai até **1000** itens por consulta (~4 MB, ~7 s). Hoje `--pages 2` rende só 48.
- Renner: o JSON traz `RefinementMenu` com contagens (categoria, marca, cor, tamanho, gênero) e `navigationState` → catálogo completo = dividir recursivamente até cada parte ter ≤ 1000 e juntar por URL. Feminino tem 18.803.
- Riachuelo feminino ~9.500 itens, 24/página, paginação `?page=N` funciona.

## Próximo passo
1. Catálogo completo Renner (subdivisão por refinamentos, `Nrpp=1000`, `--fast` sem abrir cada produto) no serviço do Easypanel, 1x/dia; corrigir `--pages` da Renner para usar `Nrpp`.
2. Catálogo completo Riachuelo (1x/dia, madrugada; ~400 páginas).
3. C&A: estudar o site e implementar.
4. Atualizar `INSTRUCOES_PARA_O_AGENTE.md` com os novos arquivos.
