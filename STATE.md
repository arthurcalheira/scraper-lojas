# Estado

## Objetivo (usuária, 2026-11-23)
O agente dela (OpenBot) acha no VPS o **catálogo completo** de **Renner e Riachuelo** (sem C&A), atualizado **de hora em hora**, sem mexer no scraper. Excluídas: pijama/moda íntima, esportivo, plus size, calçados, acessórios.

## Como está montado
- **VPS principal (Hostinger, 179.236.255.146)** — também roda o OpenBot (usuário `openbot`) e a ferramenta de WhatsApp (Docker `ferramenta-*`, Caddy 80/443; não mexer).
  - `/root/scraper`, cron `0 * * * *` → `deploy/rodar.sh` (flock `/tmp/scraper.lock`, log `logs/cron.log`).
  - Riachuelo coletada aqui (Xvfb, sessão do navegador renovada a cada 100 páginas). Renner baixada de `https://bot-scraper-renner.vlusgm.easypanel.host/`.
  - Saída em **`/srv/catalogo`** (755/644), legível pelo OpenBot.
  - Fotos em **`/srv/catalogo/fotos/riachuelo/`** e **`/srv/catalogo/fotos/renner/`**.
- **VPS Easypanel (178.104.41.66, painel :3000, projeto `bot`)** — serviço `scraper-renner` coleta a Renner no minuto 45 e serve por HTTP. Fonte: Git SSH do repo (deploy key só leitura). Deploy só pelo painel (a usuária clica).
- **Repo**: github.com/arthurcalheira/scraper-lojas (privado). Commits com `-c user.name=arthurcalheira -c user.email=333101907+arthurcalheira@users.noreply.github.com`.
- `INSTRUCOES_PARA_O_AGENTE.md` = contrato para o OpenBot (com `category` e `seen_at`); já colado no chat para a usuária.

## Achados
- Renner: listagem 403 para o IP da Hostinger; do Easypanel funciona. `No`/`Nao` ignorados; `Nrpp` até 1000; catálogo completo = partir por `RefinementMenu`. Funciona: ~12,4 mil peças/hora.
- Riachuelo: Cloudflare barra a sessão após ~150–186 páginas (sessão nova passa). A ordenação da URL é `?order=asc&sort=price` (o antigo `sort=asc:price` era ignorado). **Sem ordenação explícita a ordem muda a cada requisição**: 76–85% de peças distintas por rodada, sempre faltando as mesmas. Com preço crescente: 240/240 (Amarelo) e 97,5% no feminino inteiro.
- **CDNs de imagem (Riachuelo e Renner) bloqueiam o IP do VPS com 403.** Solução: download via `fetch()` dentro do Playwright, mesmo approach da coleta leve.

## Fotos (2026-11-25)
- **Deploy em produção desde 18:29 de 2026-11-25.**
- Commits: `24991bb` (feature completa) + `b05d807` (retry + pausa entre downloads).
- Riachuelo: reutiliza o browser da coleta (`--fotos --pasta-fotos`). Renner: modo avulso `--fotos-json` abre Playwright separado.
- Retry: 1 tentativa extra com 1.5s de pausa. `--foto-pausa 0.5` para Renner no rodar.sh.
- Índice `.index.json` por loja. Time budget 600s com early exit; fotos restantes ficam para a próxima rodada.
- Limpeza: fotos de peças ausentes do catálogo há 3+ dias são apagadas.

### Bug do índice (corrigido 2026-11-25)
O `indice[key]` era populado **antes** do download — se o download falhasse, a foto ficava marcada como feita e nunca era retentada. Correção: mover a escrita do índice para **depois** de `baixadas += 1` (download confirmado).

### Resultados da rodada com o fix (19:16–19:51 de 2026-11-25)
| Loja | Fotos no disco | Taxa da rodada | Notas |
|---|---|---|---|
| Riachuelo | 3.319 | 1210/1210 = **100%** | Zero falhas. Time budget esgotado, 3264 ficam para próxima rodada. |
| Renner | 265 | 42/150 = 28% | CDN retornando vazio em muitas fotos. 11949 ficam para próxima rodada. |

### Comparação antes/depois do fix
| Loja | Antes | Depois |
|---|---|---|
| Riachuelo | 975/981 = 99,4% | 1210/1210 = **100%** |
| Renner | 223/536 = 41,6% | 42/150 = 28% (CDN instável, não bug do scraper) |

### Fotos Renner via Easypanel (2026-11-26)
O CDN da Renner (`img.lojasrenner.com.br`) bloqueia o IP do VPS principal (~28% de sucesso). Solução: **baixar as fotos no Easypanel** (IP diferente, `requests` funciona sem bloqueio) e sincronizar para o VPS via manifesto HTTP.

**Commits:** `35001ea` (fix índice) + `a5127e9` (fotos Renner no Easypanel).

**Pipeline atual (Renner):**
1. `servico_renner.py` coleta JSON no minuto 45 e roda `baixar_fotos_renner()` — baixa fotos com `requests` (timeout 1800s, pausa 0.1s), grava em `saida/fotos/renner/`, atualiza `fotos-renner-manifest.txt`.
2. `rodar.sh` no VPS puxa manifesto, faz `comm -23` com disco local, baixa fotos novas (4 em paralelo via `curl`).
3. `python scraper.py --set-image-file` preenche `image_file` no JSON com base nas fotos em disco (sem Playwright).

**Resultados da 1ª rodada no Easypanel:**
- 2.794 fotos baixadas (de ~12k) — timeout de 1800s cortou; próximas rodadas completam.
- Sync VPS ← Easypanel: 10/10 teste, funciona.
- `--set-image-file`: 331 de 11.793 produtos preenchidos (333 fotos em disco antes do sync).

**Após sync completo (próximo cron):** ~2.794+ produtos terão `image_file`. Rodadas seguintes acumulam o restante.

### Próximo
- Riachuelo: 100% de sucesso, ~3.319 fotos. Carga completa em ~3–4 rodadas.
- Renner: ~2.794/~12k na 1ª rodada do Easypanel. ~3–4 rodadas para completar.
- Verificar volume Docker do Easypanel (se o container reiniciar sem volume, fotos se perdem).

## Histórico 23–24/11 (resumo)
- 14:31 de 23/11 última rodada "boa" do jeito antigo (7.544). 15h–21h falhas (bloqueio, depois cobertura < 80%); 22h–23h publicadas com trava 0,7 (~5.600).
- 00:00–10:00 de 24/11: toda rodada estourou 50 min — a Hostinger limitou a CPU do VPS (`sar`: steal ~68% desde 01:30). 10:20: Riachuelo pausada. 11:20: steal voltou a ~3%.
- 12:04 de 24/11: coleta leve em produção (1ª página navegador, demais `fetch()`). 17,5 min, 8.234 distintas, steal 4–5%.

## Site de fotos (repositório `solucoes-fran`, desde 14/12)
- O código e o estado do site estão em `solucoes-fran/fotos/` (`fotos/STATE.md`). Aqui só fica o envio do catálogo da Riachuelo no fim do `deploy/rodar.sh`, ligado por `deploy/fotos.env` no VPS (fora do git). Instalado no VPS em 14/12 (anterior em `deploy/rodar.sh.antes-fotos-20261214`); primeiro envio ok, 7.789 peças.
