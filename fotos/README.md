# Site de fotos das peças

Site para o celular: ela escolhe a loja, digita o número da etiqueta (ou fotografa a etiqueta), o site acha a peça e
salva a foto na pasta do Drive com o nome no modelo que a pasta já usa:

```
<referência> <tamanho> [<referência 2> <tamanho 2>] <Loja> [Novidade] [Multi]
930948092 P Renner
16581431 34 Riachuelo Novidade
1103502 P 1103507 36 Cea Novidade Multi
```

O arquivo fica sem extensão no nome, como os que já estão na pasta.

## Como cada loja é resolvida

| Loja | Número da etiqueta | Referência no nome | Como acha a peça |
|---|---|---|---|
| Renner | código do tamanho da peça (9 dígitos) | código da cor, o que o aplicativo mostra | catálogo do scraper + página da peça |
| Riachuelo | os 8 primeiros números | os 8 primeiros números | catálogo do scraper (opcional) |
| C&A | os 8 primeiros números (código do tamanho) | o número do começo da referência do produto (7 dígitos) | consulta pública do site da C&A |

**Renner.** Cada peça tem um código de produto (o `A-931168186` do link), um código por cor e um código por tamanho,
todos diferentes. O site pega o número digitado, procura no catálogo os produtos com código logo abaixo dele, abre a
página de cada um e confere se o número é de um tamanho dali. Achando, usa o código da cor. O link sai sempre sem a
interrogação e o SKU. Se não achar (peça fora do catálogo feminino ou esgotada há tempo), ela cola o link da peça.

Medido em 25/11 com 30 códigos da pasta do Drive: 18 achados (os outros eram peças antigas, fora do catálogo). Em 13
dos 18 o código sugerido foi o mesmo do arquivo; nos outros a peça era a certa e o código era de outro tamanho ou cor.
Por isso a tela mostra a peça, deixa trocar a cor e corrigir a referência antes de salvar.

**Não conferido com uma etiqueta de verdade:** que o número impresso na etiqueta da Renner é o código do tamanho. Se
for outro número, a busca pelo número não acha e o caminho é colar o link; avise para ajustar `fotos/busca.py`.

## Arquivos

- `servidor.py`: o site (HTTP, senha, rotas `/api/buscar`, `/api/etiqueta`, `/api/enviar`).
- `busca.py`: a busca da peça em cada loja e o nome do arquivo. Só lê.
- `pagina.html`: a tela.
- `drive.gs`: o Apps Script que grava na pasta do Drive (só cria arquivo e lista nomes; nunca apaga).
- `test_busca.py`: `python -m unittest fotos/test_busca.py`.
- `../Dockerfile.fotos`: a imagem para o Easypanel.

## Instalar (uma vez)

### 1. Apps Script (a porta do Drive)

1. Abra https://script.google.com com a conta dona da pasta e crie um projeto novo.
2. Apague o conteúdo e cole o `drive.gs` inteiro.
3. Troque a `CHAVE` por uma frase longa só sua (20 caracteres ou mais). Guarde-a.
4. **Implantar > Nova implantação > App da Web.** Executar como: **Eu**. Quem pode acessar: **Qualquer pessoa**.
5. Autorize o acesso ao Drive quando o Google pedir e copie o endereço que termina em `/exec`.

"Qualquer pessoa" é só o endereço: sem a `CHAVE` o script não faz nada.

### 2. Serviço no Easypanel

1. No projeto `bot`, crie um serviço novo do tipo App, com o mesmo repositório do `scraper-renner`.
2. Em Build, escolha Dockerfile e ponha o caminho `Dockerfile.fotos`.
3. Em Environment, preencha:

```
SENHA=<a senha para entrar no site, 8 caracteres ou mais>
DRIVE_WEBHOOK_URL=<o endereço /exec do passo 1>
DRIVE_TOKEN=<a CHAVE do passo 1>
ANTHROPIC_API_KEY=<opcional: liga o botão "Fotografar a etiqueta">
```

4. Em Domains, use o domínio que o Easypanel cria (porta 80, com HTTPS). O site só guarda a sessão em HTTPS.
5. Deploy. Abra o endereço no celular, entre com a senha e adicione à tela de início.

### 3. Catálogo da Riachuelo (opcional)

Sem ele o site funciona para a Riachuelo (usa os 8 primeiros números), só não mostra a peça nem o link. Para ligar:

1. No serviço do Easypanel, acrescente `CATALOGO_TOKEN=<outra frase longa>` e faça o deploy.
2. No VPS principal, crie `/root/scraper/deploy/fotos.env` com:

```
FOTOS_URL=https://<domínio do site de fotos>
FOTOS_TOKEN=<a mesma frase do CATALOGO_TOKEN>
```

O `deploy/rodar.sh` passa a mandar o `riachuelo-feminino.json` ao site no fim de cada rodada. Sem o arquivo
`fotos.env`, nada muda no VPS. O site guarda o catálogo em memória: depois de um deploy, a Riachuelo volta a aparecer
na rodada seguinte.

## Variáveis

| Variável | Para quê | Padrão |
|---|---|---|
| `SENHA` | senha do site; sem ela o serviço não sobe | — |
| `DRIVE_WEBHOOK_URL`, `DRIVE_TOKEN` | o Apps Script | — |
| `ANTHROPIC_API_KEY` | leitura da foto da etiqueta | desligada |
| `MODELO_IA` | modelo que lê a etiqueta | `claude-opus-5-5` |
| `RENNER_CATALOGO` | endereço ou arquivo do catálogo da Renner | o serviço `scraper-renner` |
| `RIACHUELO_CATALOGO` | endereço ou arquivo do catálogo da Riachuelo | vazio |
| `CATALOGO_TOKEN` | chave para receber o catálogo por `PUT /api/catalogo/riachuelo-feminino.json` | desligado |
| `PORTA` | porta do serviço | 80 |
