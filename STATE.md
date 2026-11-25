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
- Riachuelo: Cloudflare barra a sessão após ~150–186 páginas (sessão nova passa). A ordenação da URL é `?order=asc&sort=price` (o antigo `sort=asc:price` era ignorado). **Sem ordenação explícita a ordem muda a cada requisição**: 76–85% de peças distintas por rodada, sempre faltando as mesmas. Com preço crescente: 240/240 (Amarelo) e 97,5% no feminino inteiro.

## Histórico 23–24/11 (resumo)
- 14:31 de 23/11 última rodada "boa" do jeito antigo (7.544). 15h–21h falhas (bloqueio, depois cobertura < 80%); 22h–23h publicadas com trava 0,7 (~5.600).
- 00:00–10:00 de 24/11: toda rodada estourou 50 min — a Hostinger limitou a CPU do VPS (`sar`: steal ~68% desde 01:30), porque o Chromium renderizando ~380 páginas/hora ocupava a CPU. Afetou também OpenBot e ferramenta de WhatsApp.
- 10:20 de 24/11: Riachuelo **pausada** no VPS (linha comentada em `urls.txt`). 11:20: steal voltou a ~3%.

## Situação em 2026-11-24 12:25
- Coleta leve **em produção desde 12:04** (commits 3a2f2ac + d4a2ec2): 1ª página de cada sessão aberta no navegador, demais por `fetch()` sem renderizar (se o fetch falhar, abre aquela página no navegador); `--completo` usa `?order=asc&sort=price`; trava 0,9.
- 1ª rodada no VPS (12:04–12:21, 17,5 min, 0 falhas): 8.234 distintas de 8.358 (98,5%), **6.763 publicadas** após exclusões, 100% com preço, lidas pelo usuário `openbot`.
- CPU durante a coleta (`sar`): idle 30–47%, steal 4–5% (normal). Antes: idle ~7% com a coleta e steal 68% depois da limitação.
- 25/11: todas as rodadas com 0 falhas; steal 3–5%.

## Fotos (2026-11-25)
- **Pedido:** salvar a foto principal de cada peça em `/srv/catalogo/fotos/<loja>/`, JPEG 512 px q80, nome = id da peça + cor, apagar fotos de peças fora do catálogo há 3+ dias, campo `image_file` no JSON.
- **Achado:** os CDNs das duas lojas (static.riachuelo.com.br, img.lojasrenner.com.br) devolvem 403 ao IP do VPS com requests/curl. Do PC residencial, as mesmas URLs dão 200.
- **Decisão:** baixar as fotos **pelo Playwright** no VPS, usando `fetch()` dentro do navegador (mesmo approach da coleta leve da Riachuelo). A usuária autorizou explicitamente.
- **Implementação (local, não deployada):**
  - `foto_key_renner(url)` e `foto_key_riachuelo(url)`: extrai id + cor para o nome do arquivo. Testadas com URLs reais.
  - `PlaywrightFetcher.fetch_bytes(url)`: baixa binário via `page.evaluate(fetch → FileReader → base64)`.
  - `redimensionar_foto()`: Pillow, lado maior 512 px, JPEG q80.
  - `baixar_fotos()`: índice `.index.json` por loja, só baixa foto nova ou com URL diferente, time budget, limpeza de fotos velhas, preenche `image_file` in-place.
  - CLI: `--fotos`, `--pasta-fotos`, `--foto-timeout`, `--fotos-json` (modo avulso para Renner: carrega JSON, baixa fotos, grava JSON atualizado).
  - Riachuelo reutiliza o browser da coleta. Renner abre sessão Playwright separada.
- **IDs repetidos entre cores:** Renner 2.555, Riachuelo 1.246. Resolvido com id + cor (ex.: `931726619-204.jpg`, `15363546-preto.jpg`).
- **Pillow:** não está no venv do VPS; precisa instalar.
- **Disco:** 43 GB livres. ~19 mil fotos × ~30 KB ≈ 570 MB.
- **INSTRUCOES atualizado** com campo `image_file`, pasta de fotos e nova regra de imagem.

## Próximo passo
1. **Deploy:** atualizar `urls.txt` (adicionar `--fotos --pasta-fotos /srv/catalogo/fotos`), `rodar.sh` (modo `--fotos-json` para Renner, criar pastas, instalar Pillow). Requer confirmação da usuária.
2. Verificar se o Playwright do VPS consegue baixar fotos dos dois CDNs (só se sabe depois do deploy).
3. Acompanhar CPU/steal com a carga adicional de fotos.
