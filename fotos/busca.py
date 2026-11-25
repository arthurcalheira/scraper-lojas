"""Acha a peça (link, nome, foto) e a referência que vai no nome do arquivo, a partir do número da etiqueta.

- Renner: o número da etiqueta é o código de um tamanho da peça; o código que o aplicativo mostra é o da cor.
  A peça é achada pelo catálogo do scraper (código do produto logo abaixo do número) e conferida na página dela.
- Riachuelo: os 8 primeiros números da etiqueta são a referência; o link vem do catálogo do scraper.
- C&A: a peça é achada na consulta pública do site; a referência é o número do começo do código do produto.

Nenhuma função daqui grava nada: só lê o catálogo e as páginas das lojas.
"""
from __future__ import annotations

import bisect
import json
import re
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from typing import Callable
from urllib.parse import quote, urlsplit

import requests

UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/130.0 Safari/537.36"
)
RENNER = "https://www.lojasrenner.com.br"
CEA = "https://www.cea.com.br"
LOJAS = {"renner": "Renner", "riachuelo": "Riachuelo", "cea": "Cea"}

# Quantos produtos do catálogo, com o código logo abaixo do número da etiqueta, são conferidos na página.
RENNER_MAX_CANDIDATOS = 8
# Os códigos dos tamanhos ficam poucos números acima do código do produto (o mais distante visto: ~400).
RENNER_DISTANCIA_MAX = 3000
NEXT_DATA = re.compile(r'<script id="__NEXT_DATA__"[^>]*>(.*?)</script>', re.S)
RENNER_LINK = re.compile(r"A-(\d{6,12})-br", re.I)
ITEM_FOTO = re.compile(r"/item/(\d+)/")


class ErroBusca(Exception):
    """Falha ao consultar a loja ou o catálogo (rede, bloqueio, formato inesperado)."""


def so_digitos(texto: str) -> str:
    return re.sub(r"\D", "", texto or "")


def link_limpo(url: str) -> str:
    """O link da peça sem a interrogação e o que vem depois (o SKU do tamanho) e sem o fragmento."""
    return (url or "").split("#", 1)[0].split("?", 1)[0].strip()


# --------------------------------------------------------------------------- catálogo


@dataclass
class Catalogo:
    """O arquivo `<loja>-feminino.json` do scraper, lido de um endereço ou de um arquivo e guardado em memória."""

    origem: str | None
    validade_seg: int = 20 * 60
    baixar: Callable[[str], dict] | None = None
    _lido_em: float = 0.0
    _dados: dict | None = None
    _trava: threading.Lock = field(default_factory=threading.Lock)

    def _ler(self) -> dict:
        assert self.origem
        if self.baixar:
            return self.baixar(self.origem)
        if re.match(r"https?://", self.origem):
            resp = requests.get(self.origem, timeout=90, headers={"User-Agent": "site-fotos"})
            resp.raise_for_status()
            return resp.json()
        with open(self.origem, encoding="utf-8") as arquivo:
            return json.load(arquivo)

    def dados(self) -> dict | None:
        """O catálogo, relido quando passa da validade. Se a releitura falhar, fica o anterior."""
        if not self.origem:
            return self._dados
        with self._trava:
            if self._dados is None or time.time() - self._lido_em > self.validade_seg:
                try:
                    novo = self._ler()
                    if isinstance(novo, dict) and novo.get("products"):
                        self._dados = self._indexar(novo)
                except (OSError, ValueError, requests.RequestException):
                    pass
                self._lido_em = time.time()
            return self._dados

    def trocar(self, novo: dict) -> int:
        """Recebe o catálogo pronto (o envio do VPS principal). Devolve quantas peças entraram."""
        if not isinstance(novo, dict) or not novo.get("products"):
            raise ValueError("catálogo sem produtos")
        with self._trava:
            self._dados = self._indexar(novo)
            self._lido_em = time.time()
        return len(novo["products"])

    @staticmethod
    def _indexar(feed: dict) -> dict:
        por_sku: dict[str, list[dict]] = {}
        por_foto: dict[str, dict] = {}
        for peca in feed["products"]:
            if peca.get("sku"):
                por_sku.setdefault(str(peca["sku"]), []).append(peca)
            achado = ITEM_FOTO.search(peca.get("image") or "")
            if achado:
                por_foto.setdefault(achado.group(1), peca)
        numeros = sorted(int(sku) for sku in por_sku if sku.isdigit())
        return {"scraped_at": feed.get("scraped_at"), "por_sku": por_sku, "por_foto": por_foto, "numeros": numeros}


# --------------------------------------------------------------------------- Renner


@dataclass
class Renner:
    catalogo: Catalogo
    sessao: requests.Session = field(default_factory=requests.Session)
    _paginas: dict[str, tuple[float, dict]] = field(default_factory=dict)

    def _get(self, url: str, **kwargs) -> requests.Response:
        try:
            resp = self.sessao.get(url, timeout=30, headers={"User-Agent": UA, **kwargs.pop("headers", {})}, **kwargs)
        except requests.RequestException as exc:
            raise ErroBusca(f"a Renner não respondeu ({type(exc).__name__})") from exc
        if resp.status_code != 200:
            raise ErroBusca(f"a Renner respondeu {resp.status_code}")
        return resp

    def pagina(self, produto: str) -> dict | None:
        """A peça pela página do produto: nome, link e, por cor, o código da cor e os códigos dos tamanhos.

        None quando o código não é de um produto (a Renner responde 200 com a página vazia).
        """
        guardada = self._paginas.get(produto)
        if guardada and time.time() - guardada[0] < 30 * 60:
            return guardada[1]
        html = self._get(f"{RENNER}/p/x/-/A-{produto}-br.lr").text
        achado = NEXT_DATA.search(html)
        if not achado:
            raise ErroBusca("a página da Renner veio sem os dados da peça")
        peca = pagina_renner(json.loads(achado.group(1)), produto)
        if peca:
            if len(self._paginas) > 500:
                self._paginas.clear()
            self._paginas[produto] = (time.time(), peca)
        return peca

    def foto(self, produto: str, sku: str) -> str | None:
        """A foto da cor daquele SKU (a página só traz a da cor que abre primeiro)."""
        try:
            dados = self._get(
                f"{RENNER}/rest/model/lrsa/api/CatalogActor/refreshProductPage",
                params={"skuId": sku, "productId": produto, "pushSite": "rennerBrasilDesktop"},
                headers={"Accept": "application/json"},
            ).json()
            midia = (dados.get("mediaSets") or [{}])[0]
            url = midia.get("mediumImageUrl") or midia.get("largeImageUrl")
            return ("https:" + url) if url and url.startswith("//") else url
        except (ErroBusca, ValueError, AttributeError):
            return None

    def candidatos(self, numero: str) -> list[str]:
        """Os códigos de produto a conferir: o próprio número, o da foto e os do catálogo logo abaixo dele."""
        dados = self.catalogo.dados()
        ordem: list[str] = []
        if dados:
            if numero in dados["por_sku"]:
                ordem.append(numero)
            pela_foto = dados["por_foto"].get(numero)
            if pela_foto and pela_foto.get("sku"):
                ordem.append(str(pela_foto["sku"]))
            alvo = int(numero)
            fim = bisect.bisect_right(dados["numeros"], alvo)
            for codigo in reversed(dados["numeros"][max(0, fim - RENNER_MAX_CANDIDATOS):fim]):
                if alvo - codigo <= RENNER_DISTANCIA_MAX:
                    ordem.append(str(codigo))
        if numero not in ordem:
            ordem.append(numero)  # quando ela digita o código do produto de uma peça fora do catálogo
        return list(dict.fromkeys(ordem))

    def buscar(self, texto: str) -> dict:
        """Pelo número da etiqueta, pelo código do aplicativo ou pelo link da peça."""
        link = RENNER_LINK.search(texto or "")
        if link:
            produto = link.group(1)
            sku = so_digitos(dict_query(texto).get("sku", ""))
            peca = self.pagina(produto)
            if not peca:
                return nao_achou("renner", "", "Esse link não abriu uma peça da Renner. Confira se copiou o link inteiro.")
            return self._resposta(peca, sku or None)
        numero = so_digitos(texto)
        if not 8 <= len(numero) <= 10:
            return nao_achou("renner", numero, "O número da etiqueta da Renner tem 9 dígitos. Confira e tente de novo.")
        candidatos = self.candidatos(numero)
        falhas = 0
        # As páginas são pedidas juntas (4 por vez) e conferidas na ordem dos candidatos: a mais provável vence.
        with ThreadPoolExecutor(max_workers=4) as fila:
            pedidos = [fila.submit(self.pagina, produto) for produto in candidatos]
            for produto, pedido in zip(candidatos, pedidos):
                try:
                    peca = pedido.result()
                except ErroBusca:
                    falhas += 1
                    continue
                if peca and (numero == produto or cor_do_sku(peca, numero)):
                    for resto in pedidos:
                        resto.cancel()
                    return self._resposta(peca, None if numero == produto else numero)
        if falhas:
            raise ErroBusca("a Renner não respondeu agora. Tente de novo em instantes.")
        return nao_achou(
            "renner", numero,
            "Não achei essa peça pelo número. Abra a peça no aplicativo, copie o link e cole aqui.",
        )

    def _resposta(self, peca: dict, sku: str | None) -> dict:
        cor = cor_do_sku(peca, sku) if sku else None
        cor = cor or peca["cores"][0]
        tamanho = cor["tamanhos"].get(sku or "", "") if sku else ""
        do_catalogo = (self.catalogo.dados() or {"por_sku": {}})["por_sku"].get(peca["produto"], [{}])[0]
        return {
            "achou": True,
            "loja": "renner",
            "ref": cor["codigo"],
            "nome": peca["nome"],
            "cor": cor["nome"],
            "tamanho": tamanho,
            "url": peca["url"],
            "imagem": self.foto(peca["produto"], cor["codigo"]) or do_catalogo.get("image"),
            "cores": [{"nome": c["nome"], "ref": c["codigo"]} for c in peca["cores"]],
            "aviso": None,
        }


def pagina_renner(next_data: dict, produto: str) -> dict | None:
    """Tira do `__NEXT_DATA__` da página da Renner o nome, o link e as cores com os códigos."""
    props = (next_data.get("props") or {}).get("pageProps") or {}
    dados = props.get("product") or {}
    if not dados.get("displayName"):
        return None
    cores = []
    for bloco in (props.get("content") or {}).get("mainContent") or []:
        grupo = ((bloco or {}).get("record") or {}).get("groupView") if isinstance(bloco, dict) else None
        for cor in (grupo or {}).get("groupOne") or []:
            tamanhos = {str(t["skuId"]): str(t.get("name") or "") for t in cor.get("refs") or [] if t.get("skuId")}
            codigo = str(cor.get("skuId") or "")
            if not codigo:
                continue
            tamanhos.setdefault(codigo, "")
            cores.append({"nome": str(cor.get("name") or ""), "codigo": codigo, "tamanhos": tamanhos})
    if not cores:
        sku = str(dados.get("skuId") or "")
        if not sku:
            return None
        cores = [{"nome": str(dados.get("variants") or "").split("|")[0], "codigo": sku, "tamanhos": {sku: ""}}]
    caminho = re.search(r'(/p/[^"\\?]+/-/A-%s-br\.lr)' % re.escape(produto), json.dumps(next_data))
    url = RENNER + (caminho.group(1) if caminho else f"/p/x/-/A-{produto}-br.lr")
    return {"produto": produto, "nome": str(dados["displayName"]).strip(), "url": url, "cores": cores}


def cor_do_sku(peca: dict, sku: str | None) -> dict | None:
    for cor in peca["cores"]:
        if sku and sku in cor["tamanhos"]:
            return cor
    return None


def dict_query(url: str) -> dict[str, str]:
    partes = urlsplit(url.strip())
    return dict(par.split("=", 1) for par in partes.query.split("&") if "=" in par)


# --------------------------------------------------------------------------- Riachuelo


@dataclass
class Riachuelo:
    catalogo: Catalogo

    def buscar(self, texto: str) -> dict:
        achado = re.search(r"-(\d{8})_sku", texto or "")  # o link da peça colado
        numero = achado.group(1) if achado else so_digitos(texto)
        if len(numero) < 8:
            return nao_achou("riachuelo", numero, "A referência da Riachuelo são os 8 primeiros números da etiqueta.")
        ref = numero[:8]
        dados = self.catalogo.dados()
        pecas = (dados or {"por_sku": {}})["por_sku"].get(ref) or []
        if not pecas:
            motivo = (
                "Não achei essa peça no catálogo da Riachuelo (pode ter esgotado ou não ser do feminino)."
                if dados else "O catálogo da Riachuelo não está disponível agora."
            )
            return {**nao_achou("riachuelo", numero, motivo + " A referência abaixo são os 8 primeiros números."), "ref": ref}
        peca = pecas[0]
        cores = sorted({p["name"].rsplit(" - ", 1)[-1] for p in pecas if " - " in (p.get("name") or "")})
        return {
            "achou": True,
            "loja": "riachuelo",
            "ref": ref,
            "nome": peca.get("name") or "",
            "cor": ", ".join(cores) if len(pecas) > 1 else "",
            "tamanho": "",
            "url": link_limpo(peca.get("url") or ""),
            "imagem": peca.get("image"),
            "cores": [],
            "aviso": None,
        }


# --------------------------------------------------------------------------- C&A


@dataclass
class Cea:
    sessao: requests.Session = field(default_factory=requests.Session)

    def _json(self, caminho: str, params: dict) -> list:
        try:
            resp = self.sessao.get(CEA + caminho, params=params, timeout=30, headers={"User-Agent": UA})
        except requests.RequestException as exc:
            raise ErroBusca(f"a C&A não respondeu ({type(exc).__name__})") from exc
        if resp.status_code not in (200, 206):
            raise ErroBusca(f"a C&A respondeu {resp.status_code}")
        try:
            dados = resp.json()
        except ValueError as exc:
            raise ErroBusca("a C&A respondeu em formato inesperado") from exc
        return dados.get("products", []) if isinstance(dados, dict) else dados

    def buscar(self, texto: str) -> dict:
        achado = re.search(r"-(\d{6,8})-[a-z0-9_]+/p", texto or "", re.I)  # o link da peça colado
        numero = achado.group(1) if achado else so_digitos(texto)
        if len(numero) < 7:
            return nao_achou("cea", numero, "Digite pelo menos os 7 primeiros números da etiqueta da C&A.")
        # 1) os 8 primeiros números como o código do tamanho (o que a etiqueta traz)
        if len(numero) >= 8 and not achado:
            pecas = self._json(
                "/api/catalog_system/pub/products/search",
                {"_from": 0, "_to": 2, "fq": f"alternateIds_RefId:{numero[:8]}"},
            )
            if pecas:
                return self._resposta(pecas[0], numero[:8])
        # 2) o número como a referência do produto (7 dígitos nos arquivos do Drive; 8 se a loja passar a usar)
        for tamanho in dict.fromkeys((len(numero) if achado else 7, 8)):
            if len(numero) < tamanho:
                continue
            ref = numero[:tamanho]
            pecas = self._json("/api/io/_v/api/intelligent-search/product_search", {"query": ref, "count": 5})
            for peca in pecas:
                if so_digitos(str(peca.get("productReference") or "").split("-")[0]) == ref:
                    return self._resposta(peca, None)
        return {
            **nao_achou("cea", numero, "Não achei essa peça no site da C&A. Confira a referência abaixo antes de salvar."),
            "ref": numero[:8],
        }

    @staticmethod
    def _resposta(peca: dict, sku_ref: str | None) -> dict:
        referencia = str(peca.get("productReference") or "")
        ref = so_digitos(referencia.split("-")[0]) or referencia
        tamanho, imagem = "", None
        for item in peca.get("items") or []:
            refs = [str(r.get("Value")) for r in item.get("referenceId") or [] if isinstance(r, dict)]
            imagens = item.get("images") or []
            imagem = imagem or (imagens[0].get("imageUrl") if imagens else None)
            if sku_ref and sku_ref in refs:
                tamanho = str(item.get("name") or item.get("Tamanho", [""])[0] or "")
        cor = referencia.split("-", 1)[1].replace("_", " ") if "-" in referencia else ""
        return {
            "achou": True,
            "loja": "cea",
            "ref": ref,
            "nome": str(peca.get("productName") or "").strip().capitalize(),
            "cor": cor,
            "tamanho": tamanho.upper(),
            "url": link_limpo(str(peca.get("link") or "")) or f"{CEA}/{quote(str(peca.get('linkText') or ''))}/p",
            "imagem": imagem,
            "cores": [],
            "aviso": None,
        }


# --------------------------------------------------------------------------- comum


def nao_achou(loja: str, numero: str, aviso: str) -> dict:
    return {
        "achou": False, "loja": loja, "ref": "", "nome": "", "cor": "", "tamanho": "",
        "url": "", "imagem": None, "cores": [], "aviso": aviso, "numero": numero,
    }


def nome_do_arquivo(loja: str, pecas: list[dict], novidade: bool = False, multi: bool = False) -> str:
    """O nome no modelo da pasta do Drive: `<ref> <tam> [<ref2> <tam2>] <Loja> [Novidade] [Multi]`.

    Ex.: `930948092 P Renner`, `1103502 P 1103507 36 Cea`, `16581431 34 Riachuelo Novidade`.
    """
    if loja not in LOJAS:
        raise ValueError(f"loja desconhecida: {loja}")
    partes: list[str] = []
    for peca in pecas:
        ref = so_digitos(str(peca.get("ref") or ""))
        if not ref:
            raise ValueError("falta a referência de uma peça")
        partes.append(ref)
        tamanho = re.sub(r"[^A-Za-z0-9]", "", str(peca.get("tamanho") or "")).upper()
        if tamanho:
            partes.append(tamanho)
    if not partes:
        raise ValueError("nenhuma peça")
    partes.append(LOJAS[loja])
    if novidade:
        partes.append("Novidade")
    if multi:
        partes.append("Multi")
    return " ".join(partes)
