#!/usr/bin/env python3
"""
================================================================================
SCRAPER DE PRODUTOS — RIACHUELO & RENNER
================================================================================

Ferramenta para extração automática de dados de produtos das lojas Riachuelo e
Renner. Usada para alimentar ferramenta de envio de mensagens para grupos de
WhatsApp de vendedoras afiliadas.

================================================================================
SCHEMA DE SAÍDA — PRODUTO (cada item do array "products" no JSON)
================================================================================

Cada produto extraído tem EXATAMENTE estes campos:

  store           : str    — "riachuelo" ou "renner"
  name            : str    — Nome completo do produto (ex: "Calça Pool jeans barrel cintura média feminina - Amarelo Claro")
  url             : str    — URL absoluta da página do produto (ex: "https://www.riachuelo.com.br/calca-pool-jeans-...")
  image           : str?   — URL da imagem principal em alta qualidade (maior resolução disponível)
  price           : float? — Preço FINAL de venda em reais (ex: 169.99). É o preço que o cliente paga.
  original_price  : float? — Preço original/cheio, só presente quando há desconto (ex: 299.90). None se não há desconto.
  discount_pct    : int    — Percentual de desconto (ex: 36). Zero se não há desconto.
  on_sale         : bool   — True se o produto está em promoção (preço final < preço original)
  brand           : str?   — Marca do produto (ex: "Pool Jeans", "Blue Steel")
  sku             : str?   — Código SKU/ID do produto na loja
  available       : bool   — True se tem estoque, False se esgotado
  images          : list   — Lista de TODAS as URLs de imagem do produto (várias fotos/ângulos)
  description     : str?   — Descrição em texto puro (sem HTML). Sempre presente; null quando a loja
                             não forneceu (listagem da Riachuelo e Renner com --fast/--completo vêm null)
  category        : str?   — Categoria da loja, da mais ampla à mais específica, separada por " > "
                             (ex: "Feminino > Vestidos > Vestido Midi"). Renner: só com --completo
                             (senão null). Riachuelo: nomes curtos (ex: "feminino > colecao-feminino
                             > vestido > vestido-midi")
  seen_at         : str    — Quando a peça foi vista na loja pela última vez (ISO 8601 com fuso).
                             Igual ao scraped_at, exceto peças mantidas de rodadas anteriores
                             com --manter-horas
  image_file      : str?   — Caminho absoluto da foto salva em disco (JPEG, 512px, qualidade 80).
                             Presente só quando rodado com --fotos. Null se não foi possível baixar.

EXEMPLO DE SAÍDA JSON:
{
  "store": "riachuelo",
  "source_url": "https://www.riachuelo.com.br/feminino",
  "scraped_at": "2026-11-17T14:30:22-03:00",
  "count": 24,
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
      "price": 189.90,
      "original_price": 299.90,
      "discount_pct": 36,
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

EXEMPLO DE SAÍDA WHATSAPP (--format whatsapp):
🏷️ Jaqueta Parka em Jeans com Cinto Ajustável
💰 R$ 189,90 (de R$ 299,90 — 36% OFF)
🔗 https://www.lojasrenner.com.br/p/jaqueta-parka-...
📸 https://img.lojasrenner.com.br/item/931168207/zoom/3.jpg

================================================================================
URLS DE CATEGORIAS CONHECIDAS
================================================================================

RIACHUELO (padrão: riachuelo.com.br/{categoria}):
  - /feminino                    — Tudo feminino
  - /feminino/calca-jeans        — Calças jeans femininas
  - /feminino/vestido            — Vestidos
  - /feminino/blusa              — Blusas
  - /masculino                   — Tudo masculino

RENNER (padrão: lojasrenner.com.br/lista/-/N-{id}):
  - /lista/-/N-1cedzlv           — Feminino (geral)
  - Outros IDs Endeca variam; pegar do link no site.

================================================================================
USO VIA LINHA DE COMANDO
================================================================================

  python scraper.py URL [opções]

Exemplos:
  python scraper.py https://www.riachuelo.com.br/feminino --pages 3
  python scraper.py https://www.lojasrenner.com.br/lista/-/N-1cedzlv --on-sale
  python scraper.py https://www.riachuelo.com.br/feminino --sort discount --min-discount 20
  python scraper.py https://www.lojasrenner.com.br/p/jaqueta-parka/-/A-931168186-br.lr

Opções:
  --pages N          Número de páginas a extrair (padrão: 1; Riachuelo 24 produtos/página, Renner 48)
  --completo         Catálogo inteiro da listagem (ignora --pages). Falha se vier menos de 90% do total
  --excluir LISTA    Categorias a deixar de fora, separadas por vírgula (Renner: nome da loja;
                     Riachuelo: nome curto, ex. moda-intima)
  --anterior ARQ     JSON publicado na rodada anterior (para --manter-horas)
  --manter-horas H   Mantém peças do --anterior que não vieram agora mas foram vistas há < H horas
  --format FORMAT    json | whatsapp | both (padrão: both)
  --output NOME      Nome base dos arquivos de saída
  --sort OPCAO       Ordenação: relevance, release-date, best-sellers, discount, price-asc, price-desc
  --min-discount N   Filtra só produtos com desconto >= N%
  --on-sale          Filtra só produtos em promoção
  --fast             Renner: usa só dados da listagem, sem abrir cada produto (mais rápido)
  --fotos            Baixa e redimensiona a foto de cada peça (512px, JPEG q80) via navegador
  --pasta-fotos DIR  Pasta raiz das fotos; subpasta da loja é criada (ex. DIR/renner/)
  --foto-timeout S   Tempo máximo para download de fotos em segundos (padrão: 600)
  --fotos-json ARQ   Modo avulso: carrega JSON existente, baixa fotos, grava JSON com image_file
  --set-image-file ARQ  Modo leve: preenche image_file com base nas fotos em disco (sem download)

================================================================================
USO PROGRAMÁTICO (importar como módulo)
================================================================================

  from scraper import Fetcher, scrape_riachuelo, scrape_renner, Product
  from dataclasses import asdict

  fetcher = Fetcher()
  products, slug = scrape_riachuelo(fetcher, "https://www.riachuelo.com.br/feminino", pages=1, sort=None)
  for p in products:
      print(asdict(p))  # dicionário com todos os campos do schema acima

================================================================================
FONTES DE DADOS (como o scraper extrai as informações)
================================================================================

RIACHUELO:
  - Dados embutidos no HTML via tag <script id="__NEXT_DATA__"> (JSON do Next.js)
  - Listagem: __NEXT_DATA__.props.pageProps.plpShowcase.products (array)
  - Produto: __NEXT_DATA__.props.pageProps.data (objeto)
  - Imagens: URLs absolutas em static.riachuelo.com.br
  - Paginação: query param ?page=N; ordenação: ?order=asc&sort=price (sem ela a ordem muda entre
    requisições e peças repetem/somem; o --completo usa preço crescente)
  - Cloudflare: só a 1ª página de cada sessão é aberta no navegador; as outras vêm por fetch()
    de dentro dele, sem desenhar a página. A sessão é renovada a cada 100 páginas.

RENNER:
  - Listagem via API Endeca: /react/lista/-/N-{id}?Nrpp={qtd} (JSON). A API ignora o deslocamento
    (No/Nao) e devolve no máximo 1000 itens; o catálogo completo divide a busca pelos filtros
    (RefinementMenu: categoria, marca, cor, tamanho) até cada parte ter <= 1000 e junta por URL.
  - Fallback: HTML com links /p/{slug}/-/A-{id}-br.lr + JSON-LD <script type="application/ld+json">
  - Produto: __NEXT_DATA__.props.pageProps.product (objeto)
  - Fallback: API REST /rest/model/lrsa/api/CatalogActor/productBoxDataDesk
  - Imagens: URLs em img.lojasrenner.com.br (prefixar https:)
  - Se o site devolver HTTP 403 (comum em IP de servidor/VPS), o scraper troca
    sozinho para o navegador (Playwright) e faz as mesmas requisições por dentro dele.

================================================================================
DEPENDÊNCIAS: pip install requests beautifulsoup4 playwright
                playwright install chromium
================================================================================
"""

from __future__ import annotations

import argparse
import base64
import json
import os
import random
import re
import sys
import time
import unicodedata
from dataclasses import asdict, dataclass, field, fields
from datetime import datetime, timedelta
from html import unescape
from io import BytesIO
from typing import Callable
from urllib.parse import parse_qsl, urlencode, urljoin, urlparse, urlunparse

import requests
from bs4 import BeautifulSoup

try:
    from playwright.sync_api import sync_playwright, TimeoutError as PlaywrightTimeout
    HAS_PLAYWRIGHT = True
except ImportError:
    HAS_PLAYWRIGHT = False

try:
    from PIL import Image
    HAS_PILLOW = True
except ImportError:
    HAS_PILLOW = False

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/130.0.0.0 Safari/537.36"
    ),
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "pt-BR,pt;q=0.9,en;q=0.8",
}
TIMEOUT = 30
MAX_ATTEMPTS = 3
DELAY_RANGE = (1.0, 3.0)

RIACHUELO_BASE = "https://www.riachuelo.com.br"
RENNER_BASE = "https://www.lojasrenner.com.br"

# O Cloudflare da Riachuelo barra a sessão do navegador depois de ~150-186 páginas (varia com o
# horário); no catálogo completo a sessão é renovada antes disso, com uma pausa entre uma e outra.
RIACHUELO_PAGINAS_POR_SESSAO = 100
RIACHUELO_PAUSA_ENTRE_SESSOES = 30
RIACHUELO_COBERTURA_MINIMA = 0.9

# (order, sort) da URL: ?order=asc&sort=price. Sem ordenação explícita a ordem muda entre uma
# requisição e outra: a mesma peça aparece em duas páginas e ~20% somem. O catálogo completo
# usa preço crescente, que é estável.
RIACHUELO_SORTS = {
    "relevance": ("asc", "relevance"),
    "release-date": ("desc", "release-date"),
    "best-sellers": ("desc", "best-sellers"),
    "discount": ("desc", "discount"),
    "price-asc": ("asc", "price"),
    "price-desc": ("desc", "price"),
}
# Valores do parâmetro Endeca "Ns", extraídos do bundle JS da Renner.
RENNER_SORTS = {
    "release-date": "dim.product.productModel|0||dim.product.purchasable|1||prop.product.dateAvailable|1",
    "best-sellers": "dim.product.purchasable|1||prop.product.sellsInFifteenDays|1",
    "discount": "dim.product.purchasable|1||prop.product.mostDiscount|1",
    "price-asc": "dim.product.purchasable|1||prop.sku.activePrice|0",
    "price-desc": "dim.product.purchasable|1||prop.sku.activePrice|1",
}
RENNER_PRODUCT_RE = re.compile(r"/p/[^\"'\s<>?]+?/-/A-(\d+)-br\.lr")
RENNER_PAGE_SIZE = 48
# A API da Renner ignora o deslocamento (No/Nao) e devolve no máximo 1000 itens por
# consulta (Nrpp); para passar disso, a busca é dividida pelos filtros da própria loja.
RENNER_MAX_POR_CONSULTA = 1000
RENNER_FILTROS = (
    "product.category",
    "dim.product.attribute.brand",
    "dim.sku.attribute.parentcolor",
    "dim.sku.attribute.size.clean",
)
RENNER_BOX_API = "/rest/model/lrsa/api/CatalogActor/productBoxDataDesk"


class ScraperError(Exception):
    pass


@dataclass
class Product:
    store: str
    name: str
    url: str
    image: str | None = None
    price: float | None = None
    original_price: float | None = None
    discount_pct: int = 0
    on_sale: bool = False
    brand: str | None = None
    sku: str | None = None
    available: bool = True
    images: list[str] = field(default_factory=list)
    description: str | None = None
    category: str | None = None
    seen_at: str | None = None
    image_file: str | None = None

    def set_prices(self, final, regular) -> None:
        final, regular = to_float(final), to_float(regular)
        self.price = final if final is not None else regular
        if self.price is not None and regular and regular > self.price:
            self.original_price = regular
            self.discount_pct = round((regular - self.price) / regular * 100)
            self.on_sale = True
        else:
            self.original_price, self.discount_pct, self.on_sale = None, 0, False


def normalizar(texto: str) -> str:
    """'Pijama e Moda Íntima' -> 'pijama-e-moda-intima': compara nomes de categoria e slugs."""
    sem_acento = unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", "-", sem_acento.casefold()).strip("-")


def foto_key_renner(url: str) -> str | None:
    """Chave de arquivo da foto a partir da URL do produto Renner.

    /p/.../-/A-931168186-br.lr              -> 931168186
    /p/.../-/A-931726619-COR931726619-204.br.lr -> 931726619-204
    """
    if "/-/" not in url:
        return None
    tail = re.sub(r"[.-]br\.lr$", "", url.rsplit("/-/", 1)[-1])
    m = re.match(r"A-(\d+)(?:-COR\d+-(.+))?$", tail)
    if not m:
        return None
    key = m.group(1)
    if m.group(2):
        cor = re.sub(r"[^a-zA-Z0-9-]", "", m.group(2)).lower()
        if cor:
            key += "-" + cor
    return key


def foto_key_riachuelo(url: str) -> str | None:
    """Chave de arquivo da foto a partir da URL do produto Riachuelo.

    ...-15363546_sku_sku_preto   -> 15363546-preto
    ...-14016672_sku             -> 14016672
    /produto/...-KIT2000506      -> KIT2000506
    """
    seg = urlparse(url).path.rstrip("/").rsplit("/", 1)[-1]
    m = re.search(r"-(KIT\d+)$", seg, re.I)
    if m:
        return m.group(1)
    m = re.search(r"-(\d+)_sku(?:_sku)?(?:_(.+))?$", seg)
    if not m:
        return None
    key = m.group(1)
    if m.group(2):
        cor = re.sub(r"[^a-z0-9-]", "", m.group(2).lower())
        if cor:
            key += "-" + cor
    return key


def log(msg: str) -> None:
    print(msg, file=sys.stderr, flush=True)


def to_float(value) -> float | None:
    try:
        return float(value) if value not in (None, "") else None
    except (TypeError, ValueError):
        return None


def brl(value: float) -> str:
    return "R$ " + f"{value:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")


def strip_html(text: str | None) -> str | None:
    if not text:
        return None
    return re.sub(r"\s+", " ", BeautifulSoup(unescape(text), "html.parser").get_text(" ")).strip() or None


def with_query(url: str, **params) -> str:
    parts = urlparse(url)
    query = dict(parse_qsl(parts.query, keep_blank_values=True))
    query.update({k: str(v) for k, v in params.items() if v is not None})
    return urlunparse(parts._replace(query=urlencode(query)))


class Fetcher:
    """HTTP fetcher usando requests (Renner). Com browser_fallback, troca para o navegador ao levar 403."""

    def __init__(self, browser_fallback: Callable[[], PlaywrightFetcher] | None = None) -> None:
        self.session = requests.Session()
        self.session.headers.update(HEADERS)
        self._first = True
        self._browser_fallback = browser_fallback
        self._browser: PlaywrightFetcher | None = None

    def get(self, url: str, **kwargs) -> requests.Response | BrowserResponse:
        if self._browser:
            return self._browser.get(url, **kwargs)
        last_error: Exception | None = None
        for attempt in range(1, MAX_ATTEMPTS + 1):
            if not self._first:
                time.sleep(random.uniform(*DELAY_RANGE))
            self._first = False
            try:
                resp = self.session.get(url, timeout=TIMEOUT, **kwargs)
            except requests.RequestException as exc:
                last_error = exc
                log(f"  ! erro de rede ({attempt}/{MAX_ATTEMPTS}): {exc}")
                continue
            if resp.status_code == 403:
                if self._browser_fallback:
                    # IPs de datacenter (VPS) levam 403 do anti-bot; o navegador real passa
                    log("  ! HTTP 403 — bloqueado; trocando para o navegador")
                    self._browser = self._browser_fallback()
                    return self._browser.get(url, **kwargs)
                raise ScraperError(
                    f"HTTP 403 em {url} — o site bloqueou a requisição (proteção anti-bot). "
                    "Tente de outra rede/IP ou mais tarde."
                )
            if resp.status_code == 404:
                raise ScraperError(f"HTTP 404 em {url} — página não encontrada.")
            if resp.status_code == 429 or resp.status_code >= 500:
                last_error = ScraperError(f"HTTP {resp.status_code} em {url}")
                log(f"  ! HTTP {resp.status_code} ({attempt}/{MAX_ATTEMPTS}), tentando de novo")
                time.sleep(2 * attempt)
                continue
            if not resp.ok:
                raise ScraperError(f"HTTP {resp.status_code} em {url}")
            resp.encoding = resp.encoding if resp.encoding and resp.encoding.lower() != "iso-8859-1" else "utf-8"
            return resp
        raise ScraperError(f"Falha ao buscar {url}: {last_error}")

    def soup(self, url: str) -> BeautifulSoup:
        return BeautifulSoup(self.get(url).text, "html.parser")

    def close(self) -> None:
        self.session.close()
        if self._browser:
            self._browser.close()


class BrowserResponse:
    """Resposta de fetch() feito dentro do navegador, com a mesma interface usada de requests.Response."""

    def __init__(self, url: str, status_code: int, text: str) -> None:
        self.url = url
        self.status_code = status_code
        self.text = text
        self.ok = status_code < 400

    def json(self):
        return json.loads(self.text)


class PlaywrightFetcher:
    """Fetcher via Playwright (Chromium visível). Necessário para Riachuelo (Cloudflare)."""

    def __init__(self, headless: bool = False) -> None:
        if not HAS_PLAYWRIGHT:
            raise ScraperError(
                "Playwright não instalado. Para scraping da Riachuelo, execute:\n"
                "  pip install playwright\n"
                "  playwright install chromium"
            )
        self._pw = sync_playwright().start()
        self._browser = self._pw.chromium.launch(
            headless=headless,
            args=[
                "--disable-blink-features=AutomationControlled",
                "--no-first-run",
                "--no-default-browser-check",
            ],
        )
        self._context = None
        self.nova_sessao()

    def nova_sessao(self) -> None:
        """Fecha a sessão atual (cookies inclusos) e abre outra no mesmo navegador."""
        if self._context:
            self._context.close()
        self._context = self._browser.new_context(
            user_agent=HEADERS["User-Agent"],
            locale="pt-BR",
            timezone_id="America/Sao_Paulo",
            viewport={"width": 1920, "height": 1080},
        )
        # Remove indicador de automação do navigator.webdriver
        self._context.add_init_script("""
            Object.defineProperty(navigator, 'webdriver', {get: () => undefined});
            Object.defineProperty(navigator, 'plugins', {get: () => [1, 2, 3, 4, 5]});
            window.chrome = {runtime: {}};
        """)
        # imagens, mídia e fontes não servem para ler o __NEXT_DATA__ e pesariam no servidor
        self._context.route(
            "**/*",
            lambda route: route.abort()
            if route.request.resource_type in ("image", "media", "font")
            else route.continue_(),
        )
        self._page = self._context.new_page()
        self._first = True

    def _wait_for_cloudflare(self, timeout_ms: int = 30000) -> None:
        """Espera o Cloudflare resolver (challenge JS ou captcha manual)."""
        start = time.time()
        while (time.time() - start) * 1000 < timeout_ms:
            title = self._page.title().lower()
            url = self._page.url
            # Cloudflare mostra "Just a moment..." ou "Attention Required"
            if "just a moment" in title or "attention" in title or "challenge" in url:
                log("  ⏳ aguardando Cloudflare resolver...")
                time.sleep(2)
                continue
            # Verifica se o __NEXT_DATA__ apareceu (página real carregou)
            if self._page.query_selector("script#__NEXT_DATA__"):
                return
            time.sleep(1)
        raise ScraperError(
            "Cloudflare não resolveu a tempo. Se apareceu um captcha, "
            "rode de novo — o navegador vai abrir visível para você clicar."
        )

    def get_html(self, url: str) -> str:
        if not self._first:
            time.sleep(random.uniform(*DELAY_RANGE))
        self._first = False
        last_error: Exception | None = None
        for attempt in range(1, MAX_ATTEMPTS + 1):
            try:
                self._page.goto(url, wait_until="domcontentloaded", timeout=60000)
                self._wait_for_cloudflare(timeout_ms=45000)
                return self._page.content()
            except PlaywrightTimeout:
                last_error = ScraperError(f"Timeout ao carregar {url}")
                log(f"  ! timeout ({attempt}/{MAX_ATTEMPTS})")
            except ScraperError as exc:
                last_error = exc
                log(f"  ! {exc} ({attempt}/{MAX_ATTEMPTS})")
            except Exception as exc:
                last_error = ScraperError(f"Erro Playwright: {exc}")
                log(f"  ! {exc} ({attempt}/{MAX_ATTEMPTS})")
            if attempt < MAX_ATTEMPTS:
                time.sleep(3 * attempt)
        raise ScraperError(f"Falha ao buscar {url}: {last_error}")

    def soup(self, url: str) -> BeautifulSoup:
        return BeautifulSoup(self.get_html(url), "html.parser")

    def get(self, url: str, params: dict | None = None, headers: dict | None = None, **_) -> BrowserResponse:
        """fetch() de dentro da página: usa cookies e assinatura do navegador real, que o anti-bot aceita."""
        if params:
            url = with_query(url, **params)
        parts = urlparse(url)
        origin = f"{parts.scheme}://{parts.netloc}"
        if not self._page.url.startswith(origin):
            log(f"  abrindo {origin} no navegador...")
            try:
                self._page.goto(origin + "/", wait_until="load", timeout=60000)
            except PlaywrightTimeout:
                log("  ! home demorou a carregar; seguindo mesmo assim")
            time.sleep(3)  # scripts do anti-bot gravam os cookies após o load
        last_error: Exception | None = None
        for attempt in range(1, MAX_ATTEMPTS + 1):
            time.sleep(random.uniform(*DELAY_RANGE))
            try:
                result = self._page.evaluate(
                    """async ([u, h]) => {
                        const r = await fetch(u, {headers: h, credentials: 'include'});
                        return {status: r.status, text: await r.text()};
                    }""",
                    [url, headers or {}],
                )
            except Exception as exc:
                last_error = exc
                log(f"  ! erro no navegador ({attempt}/{MAX_ATTEMPTS}): {str(exc).splitlines()[0]}")
                continue
            status = result["status"]
            if status == 403:
                raise ScraperError(f"HTTP 403 em {url} — bloqueado até pelo navegador.")
            if status == 404:
                raise ScraperError(f"HTTP 404 em {url} — página não encontrada.")
            if status == 429 or status >= 500:
                last_error = ScraperError(f"HTTP {status} em {url}")
                log(f"  ! HTTP {status} ({attempt}/{MAX_ATTEMPTS}), tentando de novo")
                time.sleep(2 * attempt)
                continue
            if status >= 400:
                raise ScraperError(f"HTTP {status} em {url}")
            return BrowserResponse(url, status, result["text"])
        raise ScraperError(f"Falha ao buscar {url}: {last_error}")

    def fetch_bytes(self, url: str) -> bytes | None:
        """Baixa conteudo binario (imagem) via fetch() de dentro do navegador. Retorna bytes ou None."""
        parts = urlparse(url)
        origin = f"{parts.scheme}://{parts.netloc}"
        if not self._page.url.startswith(origin):
            log(f"  abrindo {origin} no navegador...")
            try:
                self._page.goto(origin + "/", wait_until="load", timeout=60000)
            except PlaywrightTimeout:
                log("  ! home demorou a carregar; seguindo mesmo assim")
            time.sleep(3)
        try:
            b64 = self._page.evaluate(
                """async (u) => {
                    try {
                        const r = await fetch(u, {credentials: 'include'});
                        if (!r.ok) return null;
                        const blob = await r.blob();
                        return await new Promise(resolve => {
                            const reader = new FileReader();
                            reader.onloadend = () => resolve(reader.result.split(',')[1]);
                            reader.readAsDataURL(blob);
                        });
                    } catch { return null; }
                }""",
                url,
            )
            return base64.b64decode(b64) if b64 else None
        except Exception:
            return None

    def close(self) -> None:
        try:
            self._context.close()
            self._browser.close()
            self._pw.stop()
        except Exception:
            pass


def next_data(soup: BeautifulSoup) -> dict:
    tag = soup.find("script", id="__NEXT_DATA__")
    if not tag or not tag.string:
        raise ScraperError("__NEXT_DATA__ não encontrado (o HTML do site mudou ou a página foi bloqueada).")
    try:
        return json.loads(tag.string)
    except json.JSONDecodeError as exc:
        raise ScraperError(f"__NEXT_DATA__ inválido: {exc}") from exc


def page_props(soup: BeautifulSoup) -> dict:
    return (next_data(soup).get("props") or {}).get("pageProps") or {}


def json_ld(soup: BeautifulSoup, ld_type: str) -> dict | None:
    for tag in soup.find_all("script", type="application/ld+json"):
        try:
            data = json.loads(tag.string or "")
        except json.JSONDecodeError:
            continue
        for item in data if isinstance(data, list) else [data]:
            if isinstance(item, dict) and item.get("@type") == ld_type:
                return item
    return None


def find_by_type(node, type_name: str):
    if isinstance(node, dict):
        if node.get("@type") == type_name:
            yield node
        for value in node.values():
            yield from find_by_type(value, type_name)
    elif isinstance(node, list):
        for value in node:
            yield from find_by_type(value, type_name)


# ---------------------------------------------------------------- Riachuelo


def riachuelo_from_listing(item: dict) -> Product:
    price = item.get("price") or {}
    images = [i for i in item.get("images") or [] if i]
    variations = item.get("variations") or {}
    product = Product(
        store="riachuelo",
        name=(item.get("name") or "").strip(),
        url=urljoin(RIACHUELO_BASE + "/", str(item.get("url") or "").lstrip("/")),
        image=images[0] if images else None,
        images=images,
        brand=item.get("brand") or None,
        sku=str(item["sku"]) if item.get("sku") else None,
        available=not variations or any(not v.get("soldOut") for v in variations.values() if isinstance(v, dict)),
        # categoryTree vem com repetições ("feminino > ... > short-e-bermuda > jeans > short-e-bermuda")
        category=" > ".join(dict.fromkeys(item.get("categoryTree") or [])) or None,
    )
    product.set_prices(price.get("final"), price.get("regular"))
    return product


def riachuelo_from_product(data: dict, url: str) -> Product:
    images = [m["url"] for m in data.get("media") or [] if m.get("type", "image") == "image" and m.get("url")]
    brand = ((data.get("attributes") or {}).get("brand") or {}).get("value")
    product = Product(
        store="riachuelo",
        name=(data.get("name") or "").strip(),
        url=url.split("?")[0],
        image=images[0] if images else None,
        images=images,
        brand=brand or None,
        sku=str(data["sku"]) if data.get("sku") else None,
        available=not data.get("soldOut", False),
        description=strip_html(data.get("description")),
    )
    product.set_prices(data.get("salePrice"), data.get("listPrice"))
    return product


def scrape_riachuelo(
    fetcher: PlaywrightFetcher,
    url: str,
    pages: int | None,
    sort: str | None,
    excluir: frozenset[str] = frozenset(),
) -> tuple[list[Product], str]:
    """pages=None percorre todas as páginas; aí qualquer falha aborta, para não publicar catálogo pela metade.

    Peças cuja categoria (categoryTree) tenha algum nome de `excluir` saem do resultado.
    Só a primeira página de cada sessão é aberta no navegador (passa pelo Cloudflare); as demais
    são baixadas com fetch() de dentro dela, sem desenhar a página, o que poupa CPU.
    """
    slug = "-".join(p for p in urlparse(url).path.split("/") if p) or "home"
    if pages is None and not sort:
        sort = "price-asc"
    order, sort_value = RIACHUELO_SORTS.get(sort, (None, None)) if sort else (None, None)
    products: list[Product] = []
    seen: set[str] = set()
    page = 1
    last = pages
    site_total = 0
    sessao_nova = True
    while last is None or page <= last:
        if pages is None and page > 1 and (page - 1) % RIACHUELO_PAGINAS_POR_SESSAO == 0:
            log(f"[riachuelo] renovando a sessão do navegador (pausa de {RIACHUELO_PAUSA_ENTRE_SESSOES}s)")
            time.sleep(RIACHUELO_PAUSA_ENTRE_SESSOES)
            fetcher.nova_sessao()
            sessao_nova = True
        page_url = with_query(url, page=page if page > 1 else None, order=order, sort=sort_value)
        log(f"[riachuelo] página {page}/{last or '?'}: {page_url}")
        try:
            props = None
            if not sessao_nova:
                try:
                    props = page_props(BeautifulSoup(fetcher.get(page_url).text, "html.parser"))
                except ScraperError as exc:
                    log(f"  ! fetch falhou ({str(exc).splitlines()[0][:120]}); abrindo a página no navegador")
            if props is None:
                props = page_props(fetcher.soup(page_url))
                sessao_nova = False
        except ScraperError as exc:
            if page == 1 or pages is None:
                raise
            log(f"  ! {exc} — parando na página {page - 1}")
            break

        showcase = props.get("plpShowcase")
        if not showcase:
            data = props.get("data")
            if isinstance(data, dict) and data.get("sku"):
                return [riachuelo_from_product(data, url)], f"produto-{data['sku']}"
            raise ScraperError("Página da Riachuelo sem 'plpShowcase' nem dados de produto — estrutura mudou?")

        items = showcase.get("products") or []
        for item in items:
            try:
                product = riachuelo_from_listing(item)
            except Exception as exc:  # um item quebrado não derruba a página
                log(f"  ! produto ignorado ({exc})")
                continue
            # peças que mudam de posição durante a coleta (preço alterado) podem vir duas vezes
            if product.url not in seen:
                seen.add(product.url)
                products.append(product)
        total_pages = showcase.get("totalPages") or 1
        site_total = showcase.get("total") or site_total
        if pages is None:
            last = total_pages
        log(f"  {len(items)} produtos (total no site: {site_total or '?'}, {total_pages} páginas)")
        if not items or page >= total_pages:
            break
        page += 1
    if pages is None and len(products) < site_total * RIACHUELO_COBERTURA_MINIMA:
        raise ScraperError(f"catálogo da Riachuelo incompleto: {len(products)} de {site_total}")
    fora = {normalizar(e) for e in excluir if normalizar(e)}
    if fora:
        antes = len(products)
        products = [
            p for p in products
            if not any(normalizar(parte) in fora for parte in (p.category or "").split(" > "))
        ]
        log(f"[riachuelo] {antes - len(products)} peças fora por categoria excluída; ficam {len(products)}")
    return products, slug


# ------------------------------------------------------------------- Renner


def renner_image(url: str | None) -> str | None:
    if not url:
        return None
    return "https:" + url if url.startswith("//") else url


def renner_from_record(record: dict) -> Product | None:
    attrs = record.get("attributes") or {}

    def first(key: str):
        value = attrs.get(key)
        return value[0] if isinstance(value, list) and value else value

    path = first("prop.product.url")
    if not path:
        return None
    small = first("prop.product.smallImageUrl")
    # A listagem só traz a miniatura; a versão "zoom" fica no mesmo caminho.
    image = renner_image(small.replace("/small/", "/zoom/") if small else None)
    product = Product(
        store="renner",
        name=(first("prop.product.displayName") or "").strip(),
        url=urljoin(RENNER_BASE, path),
        image=image,
        images=[image] if image else [],
        brand=first("prop.product.brand.name") or None,
        sku=first("prop.product.repositoryId"),
        available=(first("dim.product.stockStatus") or "INSTOCK") == "INSTOCK",
    )
    product.set_prices(first("prop.sku.activePrice"), first("prop.sku.listPrice"))
    return product


def renner_from_api_payload(data: dict, url: str, base: Product | None = None) -> Product:
    """Normaliza o objeto de produto do __NEXT_DATA__ ou da API productBoxDataDesk."""
    images = [
        renner_image(m.get("zoomImageUrl") or m.get("largeImageUrl") or m.get("mediumImageUrl"))
        for m in data.get("mediaSets") or []
    ]
    images = [i for i in images if i]
    product = Product(
        store="renner",
        name=(data.get("displayName") or (base.name if base else "")).strip(),
        url=url.split("?")[0],
        image=images[0] if images else (base.image if base else None),
        images=images or (base.images if base else []),
        brand=base.brand if base else None,
        sku=str(data.get("productId") or (base.sku if base else "") or "") or None,
        available=bool(data.get("purchasable", True)) and not data.get("outOfStock", False),
    )
    product.set_prices(data.get("salePrice"), data.get("listPrice"))
    return product


def renner_from_json_ld(item: dict, url: str, base: Product | None = None) -> Product:
    images = item.get("image") or []
    images = [renner_image(i) for i in ([images] if isinstance(images, str) else images)]
    offers = item.get("offers") or {}
    if isinstance(offers, list):
        offers = offers[0] if offers else {}
    brand = item.get("brand")
    match = RENNER_PRODUCT_RE.search(item.get("url") or url)
    product = Product(
        store="renner",
        name=(item.get("name") or (base.name if base else "")).strip(),
        url=(item.get("url") or url).split("?")[0],
        image=images[0] if images else None,
        images=images,
        brand=(brand.get("name") if isinstance(brand, dict) else brand) or (base.brand if base else None),
        sku=str(item.get("sku") or (match.group(1) if match else "") or "") or None,
        available="OutOfStock" not in str(offers.get("availability", "")),
        description=strip_html(item.get("description")),
    )
    product.set_prices(offers.get("price") or offers.get("lowPrice"), None)
    return product


def renner_product(fetcher: Fetcher, url: str, base: Product | None = None) -> Product:
    """Página do produto -> API productBoxDataDesk -> dados da listagem (base)."""
    try:
        soup = fetcher.soup(url)
        ld = json_ld(soup, "Product")
        try:
            data = page_props(soup).get("product")
        except ScraperError:
            data = None
        if isinstance(data, dict) and data.get("displayName"):
            product = renner_from_api_payload(data, url, base)
            if ld:
                brand = ld.get("brand")
                product.brand = product.brand or (brand.get("name") if isinstance(brand, dict) else brand)
                product.description = strip_html(ld.get("description"))
            return product
        if ld:
            return renner_from_json_ld(ld, url, base)
        raise ScraperError("página do produto sem __NEXT_DATA__.product nem JSON-LD")
    except ScraperError as exc:
        log(f"  ! página do produto falhou ({exc}); tentando API")

    match = RENNER_PRODUCT_RE.search(url)
    if match:
        try:
            resp = fetcher.get(
                RENNER_BASE + RENNER_BOX_API,
                params={
                    "pushSite": "rennerBrasilDesktop",
                    "productId": match.group(1),
                    "findCategories": "false",
                    "getVariants": "false",
                },
                headers={"Accept": "application/json"},
            )
            data = resp.json()
            if isinstance(data, dict) and data.get("displayName"):
                return renner_from_api_payload(data, url, base)
        except (ScraperError, ValueError) as exc:
            log(f"  ! API productBoxDataDesk falhou ({exc})")
    if base:
        return base
    raise ScraperError(f"Não foi possível extrair o produto {url}")


def renner_consulta(fetcher: Fetcher, path: str, nrpp: int, sort_value: str | None) -> dict:
    """Conteúdo Endeca (JSON) de uma listagem: o endpoint /react devolve o mesmo que o HTML."""
    api_url = with_query(urljoin(RENNER_BASE, "/react" + path), Nrpp=nrpp, Ns=sort_value)
    return fetcher.get(api_url, headers={"Accept": "application/json"}).json()


def renner_listing_page(fetcher: Fetcher, url: str, nrpp: int, sort_value: str | None) -> tuple[list[Product], int | None]:
    """Devolve (produtos resumidos, total de registros) dos primeiros `nrpp` itens da listagem."""
    path = urlunparse(urlparse(url)._replace(scheme="", netloc=""))
    try:
        content = renner_consulta(fetcher, path, nrpp, sort_value)
        results = next(find_by_type(content, "ResultsList"), None)
        if results and results.get("records"):
            stubs = [p for p in map(renner_from_record, results["records"]) if p]
            return stubs, results.get("totalNumRecs")
        log("  ! endpoint JSON sem ResultsList; usando o HTML")
    except (ScraperError, ValueError) as exc:
        log(f"  ! endpoint JSON falhou ({exc}); usando o HTML")

    resp = fetcher.get(with_query(url, Ns=sort_value))
    soup = BeautifulSoup(resp.text, "html.parser")
    try:
        results = next(find_by_type(next_data(soup), "ResultsList"), None)
    except ScraperError:
        results = None
    if results and results.get("records"):
        return [p for p in map(renner_from_record, results["records"]) if p], results.get("totalNumRecs")

    stubs: dict[str, Product] = {}
    item_list = json_ld(soup, "ItemList") or {}
    for element in item_list.get("itemListElement") or []:
        item = element.get("item") or {}
        if item.get("url"):
            stub = renner_from_json_ld(item, item["url"])
            if stub.image:
                stub.image = stub.image.replace("/small/", "/zoom/")
                stub.images = [stub.image]
            stubs[stub.url] = stub
    for match in RENNER_PRODUCT_RE.finditer(resp.text):
        link = urljoin(RENNER_BASE, match.group(0))
        stubs.setdefault(link, Product(store="renner", name="", url=link, sku=match.group(1)))
    return list(stubs.values()), item_list.get("numberOfItems")


def renner_catalogo_completo(
    fetcher: Fetcher, url: str, sort_value: str | None, excluir: frozenset[str] = frozenset()
) -> list[Product]:
    """Todos os produtos da listagem: divide pelos filtros da loja até cada parte caber numa consulta.

    Peças que aparecem em qualquer categoria de `excluir` (nome da loja, em qualquer nível) saem.
    """
    produtos: dict[str, Product] = {}
    categorias: dict[str, set[tuple[str, ...]]] = {}
    estado = {"consultas": 0, "esperado": None}
    visitados: set[str] = set()
    rotulos_vistos: set[str] = set()

    def visitar(path: str, nivel: int, rotulo: str, categoria: tuple[str, ...]) -> None:
        visitados.add(path)
        estado["consultas"] += 1
        if estado["consultas"] > 500:
            raise ScraperError("catálogo da Renner pediu consultas demais — estrutura mudou?")
        content = renner_consulta(fetcher, path, RENNER_MAX_POR_CONSULTA, sort_value)
        results = next(find_by_type(content, "ResultsList"), None) or {}
        total = results.get("totalNumRecs") or 0
        if estado["esperado"] is None:
            estado["esperado"] = total
        antes = len(produtos)
        for product in filter(None, map(renner_from_record, results.get("records") or [])):
            produtos.setdefault(product.url, product)
            categorias.setdefault(product.url, set()).add(categoria)
        log(f"[renner] {rotulo}: {total} no site, +{len(produtos) - antes} novos (acumulado {len(produtos)})")
        if total <= RENNER_MAX_POR_CONSULTA:
            return
        menus = {m.get("dimensionName"): m.get("refinements") or [] for m in find_by_type(content, "RefinementMenu")}
        for i in range(nivel, len(RENNER_FILTROS)):
            hierarquico = RENNER_FILTROS[i] == "product.category"
            filtros = []
            for r in menus.get(RENNER_FILTROS[i], []):
                nav, count = r.get("navigationState") or "", r.get("count") or 0
                # navigationState vem como "/<slug>/-/N-..."; o endpoint /react só aceita "/lista/-/N-..."
                caminho = "/lista/-/" + nav.split("/-/", 1)[1] if "/-/" in nav else nav
                # categoria com o mesmo total ainda abre subcategorias; nos outros filtros o total
                # tem que encolher. "visitados" impede laço infinito.
                if caminho and count > 0 and (count < total or hierarquico) and caminho not in visitados:
                    filtros.append((caminho, (r.get("label") or "").strip()))
            if filtros:
                proximo = i if hierarquico else i + 1
                for caminho, label in filtros:
                    if caminho not in visitados:
                        if hierarquico:
                            rotulos_vistos.add(normalizar(label))
                        # categorias excluídas também são visitadas: é assim que se descobre quais
                        # peças, já vistas nas consultas mais amplas, pertencem a elas
                        sub = categoria + (label,) if hierarquico else categoria
                        visitar(caminho, proximo, f"{rotulo} > {label}", sub)
                return
        log(f"  ! {rotulo}: sem filtro para dividir; ficam só {RENNER_MAX_POR_CONSULTA} de {total}")

    visitar(urlunparse(urlparse(url)._replace(scheme="", netloc="")), 0, "catálogo", ())
    esperado = estado["esperado"] or 0
    log(f"[renner] catálogo: {len(produtos)} produtos de {esperado} no site, em {estado['consultas']} consultas")
    if len(produtos) < esperado * 0.9:
        raise ScraperError(f"catálogo da Renner incompleto: {len(produtos)} de {esperado}")

    fora = {normalizar(e) for e in excluir if normalizar(e)}
    for nome in sorted(fora - rotulos_vistos):
        log(f"  ! categoria para excluir não encontrada na Renner: '{nome}'")
    resultado: list[Product] = []
    for link, product in produtos.items():
        caminhos = categorias[link]
        if any(normalizar(parte) in fora for caminho in caminhos for parte in caminho):
            continue
        product.category = " > ".join(max(caminhos, key=len)) or None
        resultado.append(product)
    if fora:
        log(f"[renner] {len(produtos) - len(resultado)} peças fora por categoria excluída; ficam {len(resultado)}")
    return resultado


def scrape_renner(
    fetcher: Fetcher,
    url: str,
    pages: int,
    sort: str | None,
    fast: bool,
    completo: bool = False,
    excluir: frozenset[str] = frozenset(),
) -> tuple[list[Product], str]:
    parts = urlparse(url)
    match = RENNER_PRODUCT_RE.search(parts.path)
    if match:
        return [renner_product(fetcher, url)], f"produto-{match.group(1)}"

    segments = [p for p in parts.path.split("/") if p and p != "-"]
    named = [s for s in segments if s not in ("lista", "c", "b", "d") and not s.startswith("N-")]
    endeca = next((s[2:] for s in segments if s.startswith("N-")), None)
    slug = "-".join(named) or endeca or dict(parse_qsl(parts.query)).get("Ntt") or "lista"

    sort_value = RENNER_SORTS.get(sort) if sort else None
    if sort and not sort_value:
        log(f"[renner] ordenação '{sort}' não existe na Renner; usando a padrão do site")

    if completo:
        # catálogo inteiro fica só com os dados da listagem: abrir cada produto levaria horas
        return renner_catalogo_completo(fetcher, url, sort_value, excluir), slug

    nrpp = min(pages * RENNER_PAGE_SIZE, RENNER_MAX_POR_CONSULTA)
    log(f"[renner] listagem: primeiros {nrpp} produtos")
    found, total = renner_listing_page(fetcher, url, nrpp, sort_value)
    stubs: dict[str, Product] = {}
    for stub in found:
        stubs.setdefault(stub.url, stub)
    log(f"  {len(stubs)} produtos (total no site: {total or '?'})")

    if not stubs:
        raise ScraperError("Nenhum produto encontrado na listagem da Renner — estrutura mudou?")
    if fast:
        return list(stubs.values()), slug

    # O preço da listagem pode estar defasado em relação à página do produto
    # (promoções entram primeiro lá), então cada produto é reconsultado.
    products: list[Product] = []
    for index, stub in enumerate(stubs.values(), 1):
        log(f"[renner] produto {index}/{len(stubs)}: {stub.name or stub.url}")
        try:
            products.append(renner_product(fetcher, stub.url, stub))
        except ScraperError as exc:
            log(f"  ! ignorado: {exc}")
    return products, slug


# -------------------------------------------------------------------- fotos


FOTO_MAX_LADO = 512
FOTO_QUALIDADE = 80
FOTO_TIMEOUT_DEFAULT = 600  # segundos


def redimensionar_foto(data: bytes, max_lado: int = FOTO_MAX_LADO, qualidade: int = FOTO_QUALIDADE) -> bytes:
    img = Image.open(BytesIO(data))
    if img.mode in ("RGBA", "P", "LA"):
        img = img.convert("RGB")
    w, h = img.size
    if max(w, h) > max_lado:
        ratio = max_lado / max(w, h)
        img = img.resize((round(w * ratio), round(h * ratio)), Image.LANCZOS)
    buf = BytesIO()
    img.save(buf, format="JPEG", quality=qualidade, optimize=True)
    return buf.getvalue()


def baixar_fotos(
    produtos: list[Product],
    loja: str,
    fetcher: PlaywrightFetcher,
    pasta_fotos: str,
    timeout: float = FOTO_TIMEOUT_DEFAULT,
    pausa: float = 0,
) -> None:
    """Baixa fotos novas/alteradas via browser, redimensiona, apaga fotos velhas.

    Atualiza product.image_file de cada produto in-place.
    O indice (chave -> url de origem + data da ultima vez que a peca foi vista) fica
    em .index.json dentro da pasta de fotos da loja.
    """
    if not HAS_PILLOW:
        log(f"[fotos] Pillow nao instalado (pip install Pillow); pulando fotos de {loja}")
        return

    os.makedirs(pasta_fotos, exist_ok=True)
    try:
        os.chmod(pasta_fotos, 0o755)
    except OSError:
        pass
    indice_path = os.path.join(pasta_fotos, ".index.json")
    try:
        with open(indice_path, encoding="utf-8") as f:
            indice = json.load(f)
    except (OSError, ValueError):
        indice = {}

    key_fn = foto_key_renner if loja == "renner" else foto_key_riachuelo
    agora = datetime.now().astimezone().isoformat(timespec="seconds")

    # Mapear cada produto para sua chave e caminho de foto
    chaves_atuais: dict[str, str] = {}  # key -> image_url
    produto_por_chave: dict[str, list[Product]] = {}
    for p in produtos:
        if not p.image:
            continue
        key = key_fn(p.url)
        if not key:
            continue
        chaves_atuais[key] = p.image
        produto_por_chave.setdefault(key, []).append(p)

    # Atualizar last_seen no indice para pecas presentes
    for key in chaves_atuais:
        if key in indice:
            indice[key]["last_seen"] = agora

    # Listar downloads necessarios (peca nova ou imagem mudou)
    tarefas = []
    for key, img_url in chaves_atuais.items():
        if key not in indice or indice[key].get("url") != img_url:
            tarefas.append((key, img_url))

    # Baixar com time budget, retry e pausa entre downloads
    baixadas = 0
    falhas = 0
    if tarefas:
        log(f"[fotos] {loja}: {len(tarefas)} fotos para baixar (de {len(chaves_atuais)} pecas com foto)")
        if pausa:
            log(f"[fotos] pausa de {pausa:.1f}s entre downloads")
        inicio = time.time()
        for key, img_url in tarefas:
            if time.time() - inicio > timeout:
                restante = len(tarefas) - baixadas - falhas
                log(f"[fotos] timeout ({timeout:.0f}s) — {restante} fotos ficam para a proxima rodada")
                break
            try:
                data = fetcher.fetch_bytes(img_url)
                if not data:
                    # retry uma vez com pausa
                    time.sleep(max(pausa, 1.5))
                    data = fetcher.fetch_bytes(img_url)
                if not data:
                    falhas += 1
                    if falhas <= 5:
                        log(f"  ! foto {key}: CDN retornou vazio")
                    continue
                data = redimensionar_foto(data)
                caminho = os.path.join(pasta_fotos, key + ".jpg")
                with open(caminho, "wb") as f:
                    f.write(data)
                try:
                    os.chmod(caminho, 0o644)
                except OSError:
                    pass
                indice[key] = {"url": img_url, "last_seen": agora}
                baixadas += 1
                if pausa and data:
                    time.sleep(pausa)
            except Exception as exc:
                falhas += 1
                if falhas <= 5:
                    log(f"  ! foto {key}: {exc}")
        log(f"[fotos] {loja}: {baixadas} baixadas, {falhas} falhas")

    # Preencher image_file em cada produto
    for key, prods in produto_por_chave.items():
        caminho = os.path.join(pasta_fotos, key + ".jpg")
        valor = caminho if os.path.isfile(caminho) else None
        for p in prods:
            p.image_file = valor

    # Limpeza: apagar fotos de pecas fora do catalogo ha 3+ dias
    limite = (datetime.now().astimezone() - timedelta(days=3)).isoformat(timespec="seconds")
    remover = [
        k for k, v in indice.items()
        if k not in chaves_atuais and v.get("last_seen", "") < limite
    ]
    for key in remover:
        try:
            os.remove(os.path.join(pasta_fotos, key + ".jpg"))
        except OSError:
            pass
        del indice[key]
    if remover:
        log(f"[fotos] {loja}: {len(remover)} fotos removidas (pecas fora do catalogo ha 3+ dias)")

    # Salvar indice
    with open(indice_path, "w", encoding="utf-8") as f:
        json.dump(indice, f, ensure_ascii=False, separators=(",", ":"))
    try:
        os.chmod(indice_path, 0o644)
    except OSError:
        pass


# -------------------------------------------------------------------- saída


def detect_store(url: str) -> str:
    host = urlparse(url).netloc.lower()
    if host.endswith("riachuelo.com.br"):
        return "riachuelo"
    if host.endswith("lojasrenner.com.br"):
        return "renner"
    raise ScraperError(f"Loja não suportada: '{host or url}'. Use riachuelo.com.br ou lojasrenner.com.br.")


def whatsapp_text(products: list[Product]) -> str:
    blocks = []
    for p in products:
        price = brl(p.price) if p.price is not None else "preço indisponível"
        if p.on_sale and p.original_price:
            price += f" (de {brl(p.original_price)} — {p.discount_pct}% OFF)"
        lines = [f"🏷️ {p.name}", f"💰 {price}", f"🔗 {p.url}"]
        if p.image:
            lines.append(f"📸 {p.image}")
        blocks.append("\n".join(lines))
    return "\n\n".join(blocks) + ("\n" if blocks else "")


def carregar_recentes(caminho: str, atuais: set[str], agora: datetime, horas: float) -> list[Product]:
    """Peças do arquivo anterior que não vieram nesta coleta mas foram vistas há menos de `horas`."""
    try:
        with open(caminho, encoding="utf-8") as fh:
            anterior = json.load(fh)
    except (OSError, ValueError):
        return []
    campos = {f.name for f in fields(Product)}
    mantidas: list[Product] = []
    for item in anterior.get("products") or []:
        visto = item.get("seen_at") or anterior.get("scraped_at")
        try:
            idade = (agora - datetime.fromisoformat(visto)).total_seconds()
        except (TypeError, ValueError):
            continue
        if item.get("url") in atuais or idade > horas * 3600:
            continue
        dados = {k: v for k, v in item.items() if k in campos}
        dados["seen_at"] = visto
        mantidas.append(Product(**dados))
    log(f"{len(mantidas)} peças mantidas do arquivo anterior (vistas nas últimas {horas:g}h)")
    return mantidas


def to_json(products: list[Product], store: str, url: str) -> str:
    payload = {
        "store": store,
        "source_url": url,
        "scraped_at": datetime.now().astimezone().isoformat(timespec="seconds"),
        "count": len(products),
        "products": [asdict(p) for p in products],
    }
    return json.dumps(payload, ensure_ascii=False, indent=2)


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Scraper de produtos da Riachuelo e da Renner.")
    parser.add_argument("url", nargs="?", help="URL de categoria/listagem ou de produto")
    parser.add_argument("--pages", type=int, default=1, help="número de páginas da listagem (padrão: 1)")
    parser.add_argument("--format", choices=["json", "whatsapp", "both"], default="both", dest="fmt")
    parser.add_argument("--output", help="nome base do arquivo de saída (padrão: gerado automaticamente)")
    parser.add_argument("--sort", choices=list(RIACHUELO_SORTS), help="ordenação da listagem")
    parser.add_argument("--min-discount", type=float, default=0, metavar="N", help="desconto mínimo em %%")
    parser.add_argument("--on-sale", action="store_true", help="só produtos em promoção")
    parser.add_argument(
        "--fast",
        action="store_true",
        help="Renner: usa só os dados da listagem, sem abrir cada produto (mais rápido; preço pode estar defasado)",
    )
    parser.add_argument(
        "--headless",
        action="store_true",
        help="Riachuelo: roda o navegador invisível (pode falhar com Cloudflare; padrão: abre visível)",
    )
    parser.add_argument(
        "--completo",
        action="store_true",
        help="catálogo inteiro da listagem (ignora --pages). Renner: só dados da listagem. "
        "Se não vier pelo menos 90%% do total do site, falha em vez de gravar catálogo pela metade",
    )
    parser.add_argument(
        "--excluir",
        default="",
        metavar="CATEGORIAS",
        help="categorias a deixar de fora, separadas por vírgula; acentos e maiúsculas não importam. "
        "Renner (com --completo): nome da loja, ex. \"Acessórios,Esportivo\". Riachuelo: nome curto "
        "da categoria, ex. \"moda-intima,esporte-fitness\". A peça sai se estiver em qualquer uma delas",
    )
    parser.add_argument(
        "--anterior",
        metavar="ARQUIVO",
        help="JSON publicado na rodada anterior; usado com --manter-horas",
    )
    parser.add_argument(
        "--manter-horas",
        type=float,
        default=0,
        metavar="H",
        help="mantém peças do --anterior que não vieram agora mas foram vistas há menos de H horas "
        "(campo seen_at guarda quando cada peça foi vista)",
    )
    parser.add_argument("--fotos", action="store_true", help="baixa e salva foto de cada peca via navegador")
    parser.add_argument(
        "--pasta-fotos",
        metavar="DIR",
        help="pasta raiz para fotos; subpasta da loja e criada automaticamente (ex. DIR/renner/)",
    )
    parser.add_argument(
        "--foto-timeout",
        type=float,
        default=FOTO_TIMEOUT_DEFAULT,
        metavar="SEG",
        help=f"tempo maximo para download de fotos em segundos (padrao: {FOTO_TIMEOUT_DEFAULT})",
    )
    parser.add_argument(
        "--foto-pausa",
        type=float,
        default=0,
        metavar="SEG",
        help="pausa em segundos entre downloads de foto (reduz rate limit do CDN; 0.5 recomendado para Renner)",
    )
    parser.add_argument(
        "--fotos-json",
        metavar="ARQUIVO",
        help="modo foto avulso: carrega JSON existente, baixa fotos e grava JSON atualizado com image_file",
    )
    parser.add_argument(
        "--set-image-file",
        metavar="ARQUIVO",
        help="modo leve: carrega JSON, preenche image_file com base nas fotos em disco, grava JSON atualizado (sem download)",
    )
    args = parser.parse_args(argv)
    if args.set_image_file:
        if not args.pasta_fotos:
            parser.error("--set-image-file requer --pasta-fotos")
    elif args.fotos_json:
        if not args.pasta_fotos:
            parser.error("--fotos-json requer --pasta-fotos")
    else:
        if not args.url:
            parser.error("url e obrigatorio (a menos que use --fotos-json ou --set-image-file)")
        if args.pages < 1:
            parser.error("--pages deve ser >= 1")
    return args


def main_set_image_file(args: argparse.Namespace) -> int:
    """Modo leve: preenche image_file com base nas fotos em disco, sem download."""
    try:
        with open(args.set_image_file, encoding="utf-8") as fh:
            feed = json.load(fh)
    except (OSError, ValueError) as exc:
        log(f"ERRO: nao consegui ler {args.set_image_file}: {exc}")
        return 1

    store = feed.get("store")
    if store not in ("riachuelo", "renner"):
        log(f"ERRO: 'store' do JSON e '{store}', esperava 'riachuelo' ou 'renner'")
        return 1

    key_fn = foto_key_renner if store == "renner" else foto_key_riachuelo
    pasta_loja = os.path.join(args.pasta_fotos, store)
    atualizados = 0
    for item in feed.get("products") or []:
        url = item.get("url", "")
        key = key_fn(url)
        if key:
            caminho = os.path.join(pasta_loja, key + ".jpg")
            if os.path.isfile(caminho):
                item["image_file"] = caminho
                atualizados += 1
            else:
                item["image_file"] = None
        else:
            item["image_file"] = None

    log(f"[set-image-file] {store}: {atualizados} produtos com foto em disco")
    json_out = json.dumps(feed, ensure_ascii=False, indent=2)
    sys.stdout.write(json_out + "\n")
    return 0


def main_fotos_json(args: argparse.Namespace) -> int:
    """Modo foto avulso: carrega JSON existente, baixa fotos via navegador, grava JSON com image_file."""
    try:
        with open(args.fotos_json, encoding="utf-8") as fh:
            feed = json.load(fh)
    except (OSError, ValueError) as exc:
        log(f"ERRO: nao consegui ler {args.fotos_json}: {exc}")
        return 1

    store = feed.get("store")
    if store not in ("riachuelo", "renner"):
        log(f"ERRO: 'store' do JSON e '{store}', esperava 'riachuelo' ou 'renner'")
        return 1

    campos = {f.name for f in fields(Product)}
    products = [Product(**{k: v for k, v in item.items() if k in campos}) for item in feed.get("products") or []]
    log(f"[fotos-json] {len(products)} produtos carregados de {args.fotos_json}")

    pasta_loja = os.path.join(args.pasta_fotos, store)
    pw_fetcher = None
    try:
        pw_fetcher = PlaywrightFetcher(headless=args.headless)
        log(f"[fotos-json] navegador aberto para baixar fotos de {store}")
        baixar_fotos(products, store, pw_fetcher, pasta_loja, args.foto_timeout, args.foto_pausa)
    except ScraperError as exc:
        log(f"ERRO: {exc}")
        return 1
    except KeyboardInterrupt:
        log("Interrompido.")
        return 130
    finally:
        if pw_fetcher:
            pw_fetcher.close()

    feed["products"] = [asdict(p) for p in products]
    json_out = json.dumps(feed, ensure_ascii=False, indent=2)
    sys.stdout.write(json_out + "\n")
    return 0


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")

    if args.set_image_file:
        return main_set_image_file(args)
    if args.fotos_json:
        return main_fotos_json(args)

    url = args.url if "://" in args.url else "https://" + args.url
    excluir = frozenset(c for c in args.excluir.split(",") if c.strip())
    fetcher = None
    pw_fetcher = None
    foto_pw = None
    try:
        store = detect_store(url)
        if store == "riachuelo":
            pw_fetcher = PlaywrightFetcher(headless=args.headless)
            log("[riachuelo] abrindo navegador" + (" (headless)" if args.headless else " (visível — aguarde)") + "...")
            pages = None if args.completo else args.pages
            products, slug = scrape_riachuelo(pw_fetcher, url, pages, args.sort, excluir)
        else:
            fetcher = Fetcher(browser_fallback=lambda: PlaywrightFetcher(headless=args.headless))
            products, slug = scrape_renner(fetcher, url, args.pages, args.sort, args.fast, args.completo, excluir)

        # Download de fotos (antes de fechar o navegador)
        if args.fotos and args.pasta_fotos:
            pasta_loja = os.path.join(args.pasta_fotos, store)
            foto_pw = pw_fetcher  # reutiliza o navegador da Riachuelo se estiver aberto
            if not foto_pw:
                foto_pw = PlaywrightFetcher(headless=args.headless)
                log(f"[fotos] abrindo navegador para fotos de {store}")
            baixar_fotos(products, store, foto_pw, pasta_loja, args.foto_timeout, args.foto_pausa)
    except ScraperError as exc:
        log(f"ERRO: {exc}")
        return 1
    except KeyboardInterrupt:
        log("Interrompido.")
        return 130
    finally:
        if foto_pw and foto_pw is not pw_fetcher:
            foto_pw.close()
        if pw_fetcher:
            pw_fetcher.close()
        if fetcher:
            fetcher.close()

    agora = datetime.now().astimezone()
    for product in products:
        product.seen_at = agora.isoformat(timespec="seconds")
    if args.anterior and args.manter_horas > 0:
        products += carregar_recentes(args.anterior, {p.url for p in products}, agora, args.manter_horas)

    total = len(products)
    if args.on_sale:
        products = [p for p in products if p.on_sale]
    if args.min_discount > 0:
        products = [p for p in products if p.discount_pct >= args.min_discount]
    log(f"{len(products)} produtos" + (f" (de {total} antes dos filtros)" if len(products) != total else ""))

    if args.output:
        base = re.sub(r"\.(json|txt)$", "", args.output, flags=re.I)
    else:
        safe_slug = re.sub(r"[^a-zA-Z0-9_-]+", "-", slug).strip("-")[:80] or "lista"
        base = f"{store}_{safe_slug}_{datetime.now():%Y%m%d_%H%M%S}"

    json_out = to_json(products, store, url)
    text_out = whatsapp_text(products)
    if args.fmt in ("json", "both"):
        with open(base + ".json", "w", encoding="utf-8") as fh:
            fh.write(json_out)
        log(f"JSON salvo em {base}.json")
    if args.fmt in ("whatsapp", "both"):
        with open(base + ".txt", "w", encoding="utf-8") as fh:
            fh.write(text_out)
        log(f"WhatsApp salvo em {base}.txt")

    sys.stdout.write(json_out + "\n" if args.fmt == "json" else text_out)
    return 0 if products else 2


if __name__ == "__main__":
    sys.exit(main())
