# Catálogo Riachuelo e Renner — instruções para o agente

Você vai usar o catálogo de moda feminina das lojas Riachuelo e Renner. Os dados já vêm prontos de um scraper que roda de hora em hora e grava arquivos JSON numa pasta deste mesmo servidor. **Você só lê esses arquivos.** Nunca acesse os sites das lojas nem rode o scraper.

## 1. Onde estão os dados

```
PASTA = /srv/catalogo
```

É uma pasta local deste servidor (o mesmo onde você roda), com leitura liberada para qualquer usuário. Não precisa de rede, senha nem token: leia os arquivos direto do disco.

Cada coleta vira dois arquivos, `<nome>.json` (dados) e `<nome>.txt` (texto pronto para WhatsApp):

| Arquivo | Conteúdo | Tamanho |
|---|---|---|
| `/srv/catalogo/riachuelo-feminino.json` | Catálogo feminino **completo** da Riachuelo, ~6.700 peças | ~8 MB |
| `/srv/catalogo/renner-feminino.json` | Catálogo feminino **completo** da Renner, ~12.400 peças | ~8 MB |

Ficam **de fora** das duas lojas: pijamas e moda íntima, esportivo/fitness, plus size, calçados e acessórios (bolsas, bijuterias, óculos etc.). Se um produto desses tipos aparecer, é erro de categoria da loja: pode ignorar.

- **Descubra os arquivos listando a pasta** (`/srv/catalogo/*.json`), em vez de fixar nomes no código. Novos arquivos seguem o padrão `<loja>-<categoria>.json`.
- **Os arquivos são grandes**: leia uma vez, guarde em memória ou no seu banco, e releia só quando `scraped_at` mudar.
- **Ignore a subpasta `.tmp`**: é área de trabalho do scraper.
- Não grave nada em `/srv/catalogo`: o scraper sobrescreve os arquivos a cada hora.

## 2. Atualização

- Os dois arquivos são atualizados **uma vez por hora**. A Riachuelo começa na hora cheia (minuto 0, horário de Brasília) e o arquivo novo aparece por volta do minuto 30. A Renner é coletada em outro servidor (começa no minuto 45 da hora anterior, leva ~20 min) e é copiada para cá junto, por volta do minuto 30.
- Por isso o `scraped_at` normal fica entre alguns minutos e ~1h45 atrás.
- **Riachuelo:** a coleta leva ~25 min e algumas peças (~2–3%) podem escapar de uma rodada, por exemplo quando mudam de preço no meio dela. Elas continuam no arquivo com os dados da última vez em que foram vistas, por até 3 horas; o campo `seen_at` de cada peça diz quando foi isso. Peça que some da loja de verdade sai do arquivo depois de 3 horas.
- O arquivo é trocado de uma vez, já completo. Você nunca lê um arquivo pela metade.
- Se uma coleta falha, o arquivo da hora anterior continua lá. Para saber se os dados estão frescos, use `scraped_at`, e não a data do arquivo.
- Regra recomendada: com `scraped_at` mais antigo que 3 horas, ainda exiba os produtos, mas trate preço e estoque como possivelmente desatualizados (e registre um aviso no log).
- Os produtos mudam a cada hora: entram, saem, mudam de preço e esgotam. Nunca presuma que um produto da hora anterior ainda existe.

## 3. Formato do JSON

```json
{
  "store": "riachuelo",
  "source_url": "https://www.riachuelo.com.br/feminino",
  "scraped_at": "2026-11-23T13:05:07-03:00",
  "count": 7544,
  "products": [
    {
      "store": "riachuelo",
      "name": "Calça Pool jeans barrel cintura média feminina - Amarelo Claro",
      "url": "https://www.riachuelo.com.br/calca-pool-jeans-barrel-cintura-media-feminina-16562704_sku_sku_amarelo-claro",
      "image": "https://static.riachuelo.com.br/RCHLO/16563352004/portrait/e1bff9b19fd756611b051f340fd9287ac8cb34a9.jpg",
      "price": 169.99,
      "original_price": null,
      "discount_pct": 0,
      "on_sale": false,
      "brand": "Pool Jeans",
      "sku": "16562704",
      "available": true,
      "images": [
        "https://static.riachuelo.com.br/RCHLO/16563352004/portrait/e1bff9b19fd756611b051f340fd9287ac8cb34a9.jpg",
        "https://static.riachuelo.com.br/RCHLO/16563352004/portrait/c1444baf6b95c543b5d74ae7f9b9a1da178fc243.jpg"
      ],
      "description": null,
      "category": "feminino > colecao-feminino > calca > calca-jeans > jeans",
      "seen_at": "2026-11-23T13:05:07-03:00",
      "image_file": "/srv/catalogo/fotos/riachuelo/16562704-amarelo-claro.jpg"
    }
  ]
}
```

Cada arquivo tem uma loja só. Uma peça do `renner-feminino.json`:

```json
    {
      "store": "renner",
      "name": "Jaqueta Parka em Jeans com Cinto Ajustável",
      "url": "https://www.lojasrenner.com.br/p/jaqueta-parka-em-jeans-com-cinto-ajustavel/-/A-931168186-br.lr",
      "image": "https://img.lojasrenner.com.br/item/931168207/zoom/3.jpg",
      "price": 239.9,
      "original_price": 299.9,
      "discount_pct": 20,
      "on_sale": true,
      "brand": "Blue Steel",
      "sku": "931168186",
      "available": true,
      "images": [
        "https://img.lojasrenner.com.br/item/931168207/zoom/3.jpg"
      ],
      "description": null,
      "category": "Feminino > Casacos e Jaquetas",
      "seen_at": "2026-11-23T14:13:26-03:00",
      "image_file": "/srv/catalogo/fotos/renner/931168186.jpg"
    }
```

### Envelope (raiz do arquivo)

| Campo | Tipo | Significado |
|---|---|---|
| `store` | `"riachuelo"` \| `"renner"` | Loja do arquivo inteiro |
| `source_url` | string | Página da loja que foi coletada |
| `scraped_at` | string ISO 8601 com fuso | Fim da coleta, ex. `2026-11-17T20:00:30-03:00` |
| `count` | inteiro | Quantidade de itens em `products` |
| `products` | lista | Produtos (formato abaixo) |

### Produto

Todo produto tem **sempre todos os campos abaixo** (os opcionais vêm como `null`, nunca ausentes).

| Campo | Tipo | Pode ser null? | Regras |
|---|---|---|---|
| `store` | `"riachuelo"` \| `"renner"` | não | |
| `name` | string | não | Nome como aparece na loja; já inclui cor/marca em alguns casos |
| `url` | string | não | Página do produto na loja. **Identificador único do produto** (ver seção 4) |
| `image` | string (URL) | raramente | Foto principal, na maior resolução disponível |
| `images` | lista de URLs | não (pode ser vazia) | Fotos da peça; a primeira é a mesma de `image`. Riachuelo traz várias; Renner traz só a principal |
| `price` | número (reais) | raramente | Preço que a cliente paga hoje. Ex.: `169.99` = R$ 169,99 |
| `original_price` | número (reais) | sim | Preço "de", só quando há desconto. `null` sem promoção |
| `discount_pct` | inteiro 0–100 | não | `(original_price − price) / original_price × 100`, arredondado. `0` sem promoção |
| `on_sale` | booleano | não | `true` só se `original_price > price` |
| `brand` | string | sim | Marca (ex.: "Pool Jeans", "Blue Steel") |
| `sku` | string | sim | Código do modelo na loja. **Não é único** (ver seção 4) |
| `available` | booleano | não | `false` = esgotado |
| `description` | string | sim | No catálogo completo vem sempre `null` nas duas lojas |
| `category` | string | raramente | Categoria da loja, da mais ampla à mais específica, separada por ` > `. **Renner**: nomes da loja, ex. `Feminino > Vestidos > Vestido Midi`. **Riachuelo**: nomes curtos, ex. `feminino > colecao-feminino > vestido > vestido-midi`. Use para filtros e vitrines por tipo de peça |
| `seen_at` | string ISO 8601 com fuso | não | Quando a peça foi vista na loja pela última vez. Normalmente igual ao `scraped_at`; na Riachuelo pode ser até 3 h mais antigo (ver seção 2). Para preço e estoque, quanto mais recente, mais confiável |
| `image_file` | string (caminho) | sim | Caminho absoluto da foto salva em disco (JPEG, lado maior 512 px, qualidade 80). `null` quando a foto não foi baixada. Use de preferência ao campo `image` para exibir no app: o arquivo é local e não depende do CDN da loja |

Categorias principais hoje — Renner (pelo 2º nível): Blusas e Camisetas, Vestidos, Calças, Bermudas e Shorts, Moda Praia, Saias, Casacos e Jaquetas, Camisas, Body, Moletom e Suéter, Coletes, Macacões e Jardineiras, Macaquinho. Riachuelo (primeiro nome depois de `feminino`/`colecao-feminino`): blusa, calca, camiseta, vestido, praia, short-e-bermuda, saia, camisa, casaco-e-jaqueta, sueter-e-cardigan, macac-o-e-macaquinho, moletom, body, blazer, regata. Uma lista de equivalência entre as duas lojas fica a cargo do app.

Nos dados reais de hoje: cerca de 60–70% das peças estão em promoção (`on_sale: true`); na Renner ~8% estão esgotadas, e a Riachuelo só lista peças com estoque.

## 4. Regras para o app

1. **Chave única é `url`**, não `sku`. A mesma peça em cores diferentes compartilha o `sku`. Se for salvar em banco, faça *upsert* por `url`.
2. **Juntar lojas:** carregue todos os arquivos e concatene `products`. Use o campo `store` para filtro/selo da loja.
3. **Preço:** formate em pt-BR (`R$ 1.234,56`). Se `price` for `null`, mostre "preço indisponível" e não mostre o produto em listas ordenadas por preço.
4. **Promoção:** mostre o preço riscado e o selo `-NN%` só quando `on_sale` for `true`. Não recalcule desconto.
5. **Esgotado:** com `available: false`, oculte o produto das vitrines ou mostre com selo "Esgotado" e sem botão de compra.
6. **Link de compra:** `url` é o link normal da loja, **não é link de afiliado**. A dona do projeto é afiliada; o app precisa transformar `url` no link de afiliado dela antes de exibir o botão. Peça a ela a regra/ferramenta de geração do link. Não invente parâmetros de afiliado.
7. **Imagens:** cada peça tem `image_file` (caminho local da foto, JPEG 512 px) e `image` (URL do CDN da loja). Prefira `image_file` quando existir: é local, rápido e não depende de rede. Se `image_file` for `null`, use `image` como fallback em `<img>` com `loading="lazy"` e trate erro com placeholder. As fotos ficam em `/srv/catalogo/fotos/<loja>/` (mesma pasta dos JSONs, legível por qualquer usuário).
8. **Tolerância a falhas:** se um arquivo não existir ou não abrir como JSON, use os outros e siga. Guarde o último JSON válido de cada arquivo.
9. **Frequência de leitura:** não há ganho em ler mais de uma vez a cada ~15 minutos; os dados só mudam de hora em hora.
10. **Nunca** acesse os sites da Riachuelo/Renner a partir do app (bloqueio anti-bot e lentidão). Tudo que existe sobre um produto está no JSON.

## 5. Texto para WhatsApp (`.txt`)

Mesmo conteúdo do JSON, já formatado. Um bloco por produto, separados por linha em branco:

```
🏷️ Jaqueta Parka em Jeans com Cinto Ajustável
💰 R$ 239,90 (de R$ 299,90 — 20% OFF)
🔗 https://www.lojasrenner.com.br/p/jaqueta-parka-em-jeans-com-cinto-ajustavel/-/A-931168186-br.lr
📸 https://img.lojasrenner.com.br/item/931168207/zoom/3.jpg
```

Sem promoção, a linha de preço é só `💰 R$ 169,99`. Os links aqui também **não** são de afiliado. Se o app gera mensagens, prefira montar a partir do JSON (já com o link de afiliado) a usar o `.txt`.

## 6. Leitura

Python (o jeito mais simples de ler a pasta):

```python
import glob, json
from datetime import datetime, timezone

produtos = {}
for caminho in sorted(glob.glob("/srv/catalogo/*.json")):
    try:
        feed = json.load(open(caminho, encoding="utf-8"))
    except (OSError, ValueError):
        continue  # arquivo ausente ou inválido: segue com os outros
    idade_h = (datetime.now(timezone.utc) - datetime.fromisoformat(feed["scraped_at"])).total_seconds() / 3600
    if idade_h > 3:
        print(f"aviso: {caminho} tem dados de {idade_h:.1f}h atrás")
    for p in feed["products"]:
        produtos[p["url"]] = p  # url é a chave única

print(len(produtos), "produtos")
```

Tipos e leitura em TypeScript (Node):

```ts
import { readdir, readFile } from "node:fs/promises";

export type Store = "riachuelo" | "renner";

export interface Product {
  store: Store;
  name: string;
  url: string;              // chave única
  image: string | null;
  images: string[];
  price: number | null;     // reais
  original_price: number | null;
  discount_pct: number;     // inteiro
  on_sale: boolean;
  brand: string | null;
  sku: string | null;       // não é único
  available: boolean;
  description: string | null;
  category: string | null;  // "Feminino > Vestidos > Vestido Midi"
  seen_at: string;          // ISO 8601: última vez que a peça foi vista na loja
  image_file: string | null; // caminho absoluto da foto local (JPEG, 512px); null se não baixou
}

export interface Feed {
  store: Store;
  source_url: string;
  scraped_at: string;       // ISO 8601 com fuso
  count: number;
  products: Product[];
}

const PASTA = "/srv/catalogo"; // seção 1

export async function loadProducts(): Promise<Product[]> {
  const files = (await readdir(PASTA)).filter((f) => f.endsWith(".json"));
  const results = await Promise.allSettled(
    files.map(async (name) => {
      const feed = JSON.parse(await readFile(`${PASTA}/${name}`, "utf8")) as Feed;
      const ageH = (Date.now() - Date.parse(feed.scraped_at)) / 3.6e6;
      if (ageH > 3) console.warn(`${name}: dados de ${ageH.toFixed(1)}h atrás`);
      return feed.products;
    }),
  );
  const byUrl = new Map<string, Product>();
  for (const r of results) {
    if (r.status === "fulfilled") r.value.forEach((p) => byUrl.set(p.url, p));
    else console.warn(r.reason);
  }
  return [...byUrl.values()];
}

export const brl = (v: number) =>
  v.toLocaleString("pt-BR", { style: "currency", currency: "BRL" });
```

## 7. O que não é responsabilidade do app

- Coletar dados, escolher categorias ou mudar a frequência: isso é configurado no scraper (`/root/scraper/urls.txt` e o serviço da Renner no Easypanel). Se precisar de uma categoria nova, peça à dona do projeto.
- Corrigir dados errados da loja (nome, foto): o app exibe o que veio.
