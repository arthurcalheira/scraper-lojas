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

## Próximo passo
1. Acompanhar as próximas rodadas e o `sar` (steal) por um dia. Se a CPU voltar a pesar: Riachuelo a cada 2 h.

## Site de fotos (2026-11-25, branch `claude/site-fotos-drive`)
- Código em `fotos/` + `Dockerfile.fotos`, testado aqui com um Drive falso (busca nas 3 lojas, envio, aviso de foto repetida). **Ainda não instalado**: falta ela criar o Apps Script e o serviço no Easypanel (`fotos/README.md`).
- Renner: o código dos arquivos do Drive é o código da cor (`groupView.groupOne[].skuId` da página); a etiqueta é tratada como o código do tamanho. Falta conferir com uma etiqueta de verdade.
- C&A: os arquivos do Drive usam a referência do produto (7 dígitos); os 8 primeiros números da etiqueta são o código do tamanho (`alternateIds_RefId`).
- A leitura da foto da etiqueta (Claude) foi testada só contra um servidor falso, sem chave real.
- **Onde parou (28/11):** ela disse que criou o serviço no Easypanel, mas ele ainda não responde em `bot-fotos.vlusgm.easypanel.host` nem em nomes parecidos. Faltam, do lado dela: cadastrar a chave SSH do serviço novo em Settings > Deploy keys do repositório, clicar em Deploy e criar o Apps Script (`fotos/drive.gs`). A sessão na nuvem não alcança o painel (178.104.41.66:3000) nem a API de deploy keys do GitHub. A imagem `Dockerfile.fotos` nunca foi montada (sem Docker na nuvem): conferir o log do primeiro deploy.
- **Ao juntar ao `main`:** o `main` recebeu commits em 25–26/11 que mexem no `deploy/rodar.sh`; este branch também mexe nele (envio opcional do catálogo da Riachuelo, no fim do arquivo). Rebase com atenção a esse arquivo.
