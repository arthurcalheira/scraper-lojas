# Scraper Riachuelo & Renner

Extrai produtos (foto, preço final, preço original, desconto, nome, URL, marca, SKU, estoque) para a ferramenta de envio a grupos de WhatsApp de vendedoras e para o site via OpenBot.

## Arquivos
- `scraper.py` — scraper único. A docstring do topo é a documentação lida pelo OpenBot (schema, exemplos, uso): manter atualizada ao mudar campos ou CLI.
- `urls.txt` — coletas agendadas: `<nome> <url> [opções]`, uma por linha.
- `deploy/instalar.sh` — instala no VPS (Ubuntu/Debian) e agenda o cron de hora em hora.
- `deploy/rodar.sh` — roda as coletas; grava `/srv/catalogo/<nome>.json|.txt` (variável `SAIDA`) com troca atômica e mantém o arquivo anterior se falhar. Baixa a Renner do serviço no Easypanel.
- `servico_renner.py` + `Dockerfile` + `urls_renner.txt` — serviço `scraper-renner` no Easypanel (a Renner bloqueia o IP do VPS principal).
- `deploy/fotos.env` (só no VPS, fora do git) — se existir, o `rodar.sh` manda o `riachuelo-feminino.json` ao site de fotos (repositório `solucoes-fran`, pasta `fotos/`).
- `INSTRUCOES_PARA_O_AGENTE.md` — contrato dos dados para o agente que gera o app. Manter em sincronia ao mudar campos, nomes de arquivo ou a forma de acesso (`BASE_URL`).

## Particularidades dos sites
- Riachuelo: Cloudflare bloqueia `requests` e Playwright headless. Só passa com Chromium visível + stealth. Em servidor sem tela, rodar via `xvfb-run`.
- Renner: `requests` simples funciona em IP residencial (API Endeca `/react/lista/...`). No VPS (Hostinger) a listagem (`/react`, `/lista`, `/c`, `/rest`) leva 403 até pelo navegador; páginas de produto `/p/...` abrem normalmente.
- **Fotos:** os CDNs de imagem das duas lojas também bloqueiam o IP do VPS com 403 (requests/curl). O scraper baixa fotos via `fetch()` dentro do Playwright (mesmo approach da coleta leve da Riachuelo). Para Riachuelo reutiliza o browser da coleta; para Renner abre sessão Playwright separada (`--fotos-json`).
- O `xvfb-run` do Ubuntu redireciona o stderr do programa para o stdout — não descartar o stdout dele sem separar antes.
- Não substituir arquivos no VPS perto da hora cheia (o cron roda no minuto 0; bash lê o script enquanto executa).

## Regras
- Não versionar `.venv/`, `saida/`, `logs/`.
- Deploy no VPS altera servidor externo: confirmar com o usuário antes.
