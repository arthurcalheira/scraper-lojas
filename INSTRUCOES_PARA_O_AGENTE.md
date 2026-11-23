# Dados de produtos Riachuelo e Renner — instruções para o agente do app

Você vai construir um app que exibe produtos de moda das lojas Riachuelo e Renner. Os dados já vêm prontos de um scraper que roda num servidor de hora em hora e grava arquivos JSON. **O app só lê esses arquivos.** Ele nunca acessa os sites das lojas.

## 1. Onde estão os dados

```
BASE_URL = <A DEFINIR — endereço HTTP do servidor de dados>
```

> Ainda não existe endereço público. Hoje os arquivos estão só dentro do servidor e o servidor vai mudar. Quando a dona do projeto informar o `BASE_URL`, troque apenas esta linha. Até lá, use os exemplos da seção 3 como dados de teste.

Cada coleta vira dois arquivos, `<nome>.json` (dados) e `<nome>.txt` (texto pronto para WhatsApp):

| Arquivo | Conteúdo | Situação |
|---|---|---|
| `{BASE_URL}/riachuelo-feminino.json` | Riachuelo, feminino, 2 páginas (~48 produtos) | funcionando |
| `{BASE_URL}/renner-feminino.json` | Renner, feminino, 2 páginas (~96 produtos) | indisponível até o servidor novo; o arquivo pode não existir (HTTP 404) |

Novas categorias podem aparecer com outros nomes, sempre no padrão `<loja>-<categoria>.json`. Não fixe a lista no código: deixe os arquivos numa configuração fácil de editar.

## 2. Atualização

- A coleta roda a cada hora cheia (minuto 0, horário de Brasília) e leva alguns minutos.
- O arquivo é trocado de uma vez, já completo. Você nunca lê um arquivo pela metade.
- Se uma coleta falha, o arquivo da hora anterior continua lá. Para saber se os dados estão frescos, use `scraped_at`, e não a data do arquivo.
- Regra recomendada: com `scraped_at` mais antigo que 3 horas, ainda exiba os produtos, mas trate preço e estoque como possivelmente desatualizados (e registre um aviso no log).
- Os produtos mudam a cada hora: entram, saem, mudam de preço e esgotam. Nunca presuma que um produto da hora anterior ainda existe.

## 3. Formato do JSON

```json
{
  "store": "riachuelo",
  "source_url": "https://www.riachuelo.com.br/feminino",
  "scraped_at": "2026-11-17T20:00:30-03:00",
  "count": 48,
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
      "description": null
    },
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
        "https://img.lojasrenner.com.br/item/931168207/zoom/3.jpg",
        "https://img.lojasrenner.com.br/item/931168207/zoom/4.jpg"
      ],
      "description": "Jaqueta com modelo parka confeccionada em algodão certificado BCI em jeans estruturado."
    }
  ]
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
| `images` | lista de URLs | não (pode ser vazia) | Todas as fotos; normalmente a primeira é a mesma de `image` |
| `price` | número (reais) | raramente | Preço que a cliente paga hoje. Ex.: `169.99` = R$ 169,99 |
| `original_price` | número (reais) | sim | Preço "de", só quando há desconto. `null` sem promoção |
| `discount_pct` | inteiro 0–100 | não | `(original_price − price) / original_price × 100`, arredondado. `0` sem promoção |
| `on_sale` | booleano | não | `true` só se `original_price > price` |
| `brand` | string | sim | Marca (ex.: "Pool Jeans", "Blue Steel") |
| `sku` | string | sim | Código do modelo na loja. **Não é único** (ver seção 4) |
| `available` | booleano | não | `false` = esgotado |
| `description` | string | sim | Texto puro, sem HTML. Riachuelo vem `null`; Renner vem preenchida |

Nos dados reais de hoje: a maioria dos produtos está sem promoção (80–95%, com `original_price: null`); na Renner, cerca de 1 em 6 está esgotado.

## 4. Regras para o app

1. **Chave única é `url`**, não `sku`. A mesma peça em cores diferentes compartilha o `sku` (na Riachuelo, 6 de 48 produtos repetem `sku`). Se for salvar em banco, faça *upsert* por `url`.
2. **Juntar lojas:** carregue todos os arquivos e concatene `products`. Use o campo `store` para filtro/selo da loja.
3. **Preço:** formate em pt-BR (`R$ 1.234,56`). Se `price` for `null`, mostre "preço indisponível" e não mostre o produto em listas ordenadas por preço.
4. **Promoção:** mostre o preço riscado e o selo `-NN%` só quando `on_sale` for `true`. Não recalcule desconto.
5. **Esgotado:** com `available: false`, oculte o produto das vitrines ou mostre com selo "Esgotado" e sem botão de compra.
6. **Link de compra:** `url` é o link normal da loja, **não é link de afiliado**. A dona do projeto é afiliada; o app precisa transformar `url` no link de afiliado dela antes de exibir o botão. Peça a ela a regra/ferramenta de geração do link. Não invente parâmetros de afiliado.
7. **Imagens:** as URLs apontam para os servidores das lojas (`static.riachuelo.com.br`, `img.lojasrenner.com.br`) e podem ser usadas direto em `<img>`. Use `loading="lazy"` e trate erro de imagem com um placeholder (a loja pode trocar a foto entre uma coleta e outra).
8. **Tolerância a falhas:** se um arquivo der 404 ou erro de rede, mostre os outros e siga. Faça cache do último JSON válido de cada arquivo.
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

## 6. Tipos e leitura (TypeScript)

```ts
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
}

export interface Feed {
  store: Store;
  source_url: string;
  scraped_at: string;       // ISO 8601 com fuso
  count: number;
  products: Product[];
}

const BASE_URL = process.env.PRODUCTS_BASE_URL!; // seção 1
const FEEDS = ["riachuelo-feminino", "renner-feminino"];

export async function loadProducts(): Promise<Product[]> {
  const results = await Promise.allSettled(
    FEEDS.map(async (name) => {
      const res = await fetch(`${BASE_URL}/${name}.json`);
      if (!res.ok) throw new Error(`${name}: HTTP ${res.status}`);
      const feed = (await res.json()) as Feed;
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

- Coletar dados, escolher categorias ou mudar a frequência: isso é configurado no servidor do scraper (arquivo `urls.txt`). Se o app precisar de uma categoria nova, peça à dona do projeto.
- Corrigir dados errados da loja (nome, foto): o app exibe o que veio.
