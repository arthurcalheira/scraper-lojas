# Estado

## Objetivo (definido pela usuária em 2026-11-23)
O agente de IA dela precisa achar, num endereço do VPS, o **catálogo completo** de **Renner, C&A e Riachuelo** em arquivos prontos, sem mexer no scraper.

## Decisão de arquitetura (revisada em 2026-11-23: usuária quer os dados no VPS Hostinger)
- Dados finais e `BASE_URL` no VPS Hostinger (179.236.255.146), onde já rodam Riachuelo e a ferramenta dela.
- Só a coleta da Renner roda no VPS do Easypanel (178.104.41.66), porque a Renner bloqueia o IP da Hostinger. Vai como serviço do Easypanel (deploy por GitHub, sem SSH/senha), expondo o `renner-*.json` por HTTP; o cron da Hostinger baixa esse arquivo a cada hora.
- Usuária não lembra a senha root do VPS Easypanel; SSH lá não é necessário nesse desenho.
- GitHub logado neste PC: conta `arthurcalheira` (gh, escopo repo). Easypanel puxa hoje `francynecalheira/Scraper-Multimarcas` — conferir qual conta GitHub o Easypanel enxerga.

## Escopo novo (impacto)
- C&A: não existe no scraper. Precisa investigar o site e implementar.
- Catálogo completo: centenas de páginas por loja (Riachuelo feminino ~9.500 produtos; Renner feminino ~18.800). Não cabe de hora em hora. Plano: catálogo completo 1x por dia (madrugada) + preços das categorias principais de hora em hora (a definir).

## Feito
- Scraper Renner + Riachuelo funcionando; JSON com dedup, `description` sempre presente, `scraped_at` com fuso.
- VPS antigo (Hostinger): Riachuelo OK via Xvfb; Renner bloqueada (403 na listagem).
- VPS Easypanel: listagem da Renner responde 200 com JSON real (testado pelo console do serviço `bot/scraper`, sem alterar nada).
- `INSTRUCOES_PARA_O_AGENTE.md` escrito; falta o `BASE_URL` real.

## Próximo passo
1. Usuária autoriza a chave `scraper_vps` no VPS do Easypanel (comando com a chave pública).
2. Instalar lá, testar Renner e Riachuelo, publicar `saida/` por HTTP.
3. Implementar C&A.
4. Coleta do catálogo completo (diária) e atualizar `INSTRUCOES_PARA_O_AGENTE.md` com `BASE_URL` e lista de arquivos.
