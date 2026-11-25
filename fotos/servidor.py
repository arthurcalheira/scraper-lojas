#!/usr/bin/env python3
"""Site de fotos das peças: acha a peça pela etiqueta e salva a foto na pasta do Drive com o nome no modelo.

Roda no Easypanel (Dockerfile.fotos), ao lado do serviço scraper-renner. Configuração por variáveis de ambiente:

  SENHA                   obrigatória: a senha que ela digita para entrar no site
  DRIVE_WEBHOOK_URL       endereço do Apps Script (fotos/drive.gs) que grava na pasta do Drive
  DRIVE_TOKEN             a mesma chave escrita no Apps Script
  ANTHROPIC_API_KEY       opcional: liga a leitura da foto da etiqueta
  MODELO_IA               modelo que lê a etiqueta (padrão claude-opus-5-5)
  RENNER_CATALOGO         endereço ou arquivo do renner-feminino.json (padrão: o serviço scraper-renner)
  RIACHUELO_CATALOGO      endereço ou arquivo do riachuelo-feminino.json (opcional)
  CATALOGO_TOKEN          opcional: chave para o VPS principal mandar o catálogo da Riachuelo (PUT /api/catalogo/...)
  PORTA                   padrão 80

Sem SENHA o serviço não sobe: o site grava no Drive dela e fica num endereço público.
"""
from __future__ import annotations

import base64
import hashlib
import hmac
import http.server
import json
import os
import re
import sys
import threading
import time
from datetime import datetime
from http import HTTPStatus
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

import requests

sys.path.insert(0, str(Path(__file__).resolve().parent))
import busca  # noqa: E402

BASE = Path(__file__).resolve().parent
PORTA = int(os.environ.get("PORTA", "80"))
SENHA = os.environ.get("SENHA", "")
DRIVE_WEBHOOK_URL = os.environ.get("DRIVE_WEBHOOK_URL", "")
DRIVE_TOKEN = os.environ.get("DRIVE_TOKEN", "")
CATALOGO_TOKEN = os.environ.get("CATALOGO_TOKEN", "")
MODELO_IA = os.environ.get("MODELO_IA", "claude-opus-5-5")
RENNER_CATALOGO = os.environ.get("RENNER_CATALOGO", "https://bot-scraper-renner.vlusgm.easypanel.host/renner-feminino.json")
RIACHUELO_CATALOGO = os.environ.get("RIACHUELO_CATALOGO", "")

FOTO_MAX = 25 * 1024 * 1024       # uma foto de celular tem de 2 a 8 MB
ETIQUETA_MAX = 8 * 1024 * 1024    # a tela já reduz a foto da etiqueta antes de mandar
CATALOGO_MAX = 60 * 1024 * 1024
COOKIE = "fotos"
SESSAO_DIAS = 90
TIPOS_DE_FOTO = {"image/jpeg", "image/png", "image/webp", "image/heic", "image/heif"}


def log(msg: str) -> None:
    print(f"[{datetime.now():%Y-%m-%d %H:%M:%S}] {msg}", flush=True)


# --------------------------------------------------------------------------- sessão


def assinatura(validade: int) -> str:
    chave = hashlib.sha256(("fotos:" + SENHA).encode()).digest()
    return hmac.new(chave, str(validade).encode(), hashlib.sha256).hexdigest()


def cookie_novo() -> str:
    validade = int(time.time()) + SESSAO_DIAS * 86400
    return f"{validade}.{assinatura(validade)}"


def cookie_vale(valor: str) -> bool:
    validade, _, assinado = (valor or "").partition(".")
    if not validade.isdigit() or int(validade) < time.time():
        return False
    return hmac.compare_digest(assinado, assinatura(int(validade)))


class Tentativas:
    """Freio da senha errada: depois de 8 erros em 10 minutos, o endereço espera."""

    def __init__(self) -> None:
        self._erros: dict[str, list[float]] = {}
        self._trava = threading.Lock()

    def bloqueado(self, quem: str) -> bool:
        with self._trava:
            recentes = [t for t in self._erros.get(quem, []) if time.time() - t < 600]
            self._erros[quem] = recentes
            return len(recentes) >= 8

    def errou(self, quem: str) -> None:
        with self._trava:
            self._erros.setdefault(quem, []).append(time.time())


# --------------------------------------------------------------------------- etiqueta (IA)

PROMPT_ETIQUETA = """Esta é a foto da etiqueta de uma peça de roupa da loja {loja} (Brasil).

Leia a etiqueta e devolva:
- "numeros": todos os números com 7 dígitos ou mais que aparecem impressos (código embaixo do código de barras, \
referência, código do item), só os dígitos, sem espaços nem pontos. Junte os grupos de um mesmo número que a etiqueta \
separa por espaço. Ponha primeiro o que mais parece ser o código da peça. Não inclua preço, CNPJ nem telefone.
- "tamanho": o tamanho da peça como está na etiqueta (PP, P, M, G, GG, 34, 36, 38...), ou "" se não aparecer.
- "legivel": false se a foto não mostra uma etiqueta ou não dá para ler os números.

Copie os dígitos exatamente como estão. Se um dígito estiver ilegível, não chute: deixe o número de fora."""

ESQUEMA_ETIQUETA = {
    "type": "object",
    "properties": {
        "numeros": {"type": "array", "items": {"type": "string"}},
        "tamanho": {"type": "string"},
        "legivel": {"type": "boolean"},
    },
    "required": ["numeros", "tamanho", "legivel"],
    "additionalProperties": False,
}


def ler_etiqueta(foto: bytes, tipo: str, loja: str) -> dict:
    """Manda a foto da etiqueta ao Claude e devolve os números lidos e o tamanho."""
    import anthropic  # só é preciso quando a leitura por foto está ligada

    cliente = anthropic.Anthropic()
    try:
        resposta = cliente.beta.messages.create(
            model=MODELO_IA,
            max_tokens=2000,
            betas=["server-side-fallback-2026-07-01"],
            fallbacks="default",
            output_config={"effort": "low", "format": {"type": "json_schema", "schema": ESQUEMA_ETIQUETA}},
            messages=[{
                "role": "user",
                "content": [
                    {"type": "image", "source": {"type": "base64", "media_type": tipo, "data": base64.standard_b64encode(foto).decode()}},
                    {"type": "text", "text": PROMPT_ETIQUETA.format(loja=busca.LOJAS[loja])},
                ],
            }],
        )
    except anthropic.AuthenticationError as exc:
        raise busca.ErroBusca("a chave da IA não foi aceita. Confira ANTHROPIC_API_KEY.") from exc
    except anthropic.RateLimitError as exc:
        raise busca.ErroBusca("a IA está ocupada agora. Tente de novo ou digite o número.") from exc
    except anthropic.APIStatusError as exc:
        raise busca.ErroBusca(f"a IA respondeu {exc.status_code}. Digite o número da etiqueta.") from exc
    except anthropic.APIConnectionError as exc:
        raise busca.ErroBusca("não consegui falar com a IA. Digite o número da etiqueta.") from exc
    if resposta.stop_reason == "refusal":
        raise busca.ErroBusca("a IA não leu essa foto. Digite o número da etiqueta.")
    texto = next((bloco.text for bloco in resposta.content if bloco.type == "text"), "")
    try:
        dados = json.loads(texto)
    except ValueError as exc:
        raise busca.ErroBusca("a IA respondeu em formato inesperado. Digite o número da etiqueta.") from exc
    numeros = [busca.so_digitos(n) for n in dados.get("numeros") or []]
    return {
        "numeros": [n for n in dict.fromkeys(numeros) if len(n) >= 7][:8],
        "tamanho": re.sub(r"[^A-Za-z0-9]", "", str(dados.get("tamanho") or "")).upper()[:4],
        "legivel": bool(dados.get("legivel")),
    }


# --------------------------------------------------------------------------- Drive


def drive(acao: str, **campos) -> dict:
    """Chama o Apps Script que grava na pasta do Drive (fotos/drive.gs)."""
    if not DRIVE_WEBHOOK_URL or not DRIVE_TOKEN:
        raise busca.ErroBusca("o Drive ainda não está ligado (faltam DRIVE_WEBHOOK_URL e DRIVE_TOKEN).")
    try:
        resp = requests.post(DRIVE_WEBHOOK_URL, json={"token": DRIVE_TOKEN, "acao": acao, **campos}, timeout=120)
        dados = resp.json()
    except requests.RequestException as exc:
        raise busca.ErroBusca(f"o Drive não respondeu ({type(exc).__name__}).") from exc
    except ValueError as exc:
        raise busca.ErroBusca("o Drive respondeu em formato inesperado. Confira a implantação do Apps Script.") from exc
    if not isinstance(dados, dict) or not dados.get("ok"):
        raise busca.ErroBusca(f"o Drive recusou: {(dados or {}).get('erro', 'sem mensagem')}")
    return dados


# --------------------------------------------------------------------------- servidor


class Site:
    def __init__(self) -> None:
        self.renner = busca.Renner(busca.Catalogo(RENNER_CATALOGO))
        self.riachuelo = busca.Riachuelo(busca.Catalogo(RIACHUELO_CATALOGO or None))
        self.cea = busca.Cea()
        self.tentativas = Tentativas()

    def buscar(self, loja: str, texto: str) -> dict:
        if loja == "renner":
            return self.renner.buscar(texto)
        if loja == "riachuelo":
            return self.riachuelo.buscar(texto)
        if loja == "cea":
            return self.cea.buscar(texto)
        raise ValueError("loja desconhecida")


SITE = Site()


class Pedido(http.server.BaseHTTPRequestHandler):
    server_version = "fotos"
    protocol_version = "HTTP/1.1"

    def log_message(self, formato: str, *args) -> None:  # o log padrão escreve o endereço de quem pede
        pass

    # ---- respostas

    def responder(self, status: int, corpo: bytes, tipo: str, extra: dict[str, str] | None = None) -> None:
        self.send_response(status)
        self.send_header("Content-Type", tipo)
        self.send_header("Content-Length", str(len(corpo)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("X-Frame-Options", "DENY")
        for chave, valor in (extra or {}).items():
            self.send_header(chave, valor)
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(corpo)

    def json(self, dados: dict, status: int = 200, extra: dict[str, str] | None = None) -> None:
        self.responder(status, json.dumps(dados, ensure_ascii=False).encode(), "application/json; charset=utf-8", extra)

    def erro(self, status: int, mensagem: str) -> None:
        self.json({"ok": False, "erro": mensagem}, status)

    # ---- pedido

    def quem(self) -> str:
        return (self.headers.get("X-Forwarded-For") or self.client_address[0]).split(",")[0].strip()

    def logado(self) -> bool:
        for parte in (self.headers.get("Cookie") or "").split(";"):
            nome, _, valor = parte.strip().partition("=")
            if nome == COOKIE and cookie_vale(valor):
                return True
        return False

    def corpo(self, limite: int) -> bytes | None:
        """O corpo do pedido, ou None (já respondido) se for grande demais ou sem tamanho."""
        tamanho = self.headers.get("Content-Length", "")
        if not tamanho.isdigit():
            self.close_connection = True
            self.erro(HTTPStatus.LENGTH_REQUIRED, "pedido sem tamanho")
            return None
        if int(tamanho) > limite:
            self.close_connection = True
            self.erro(HTTPStatus.REQUEST_ENTITY_TOO_LARGE, f"arquivo grande demais (máximo {limite // 1024 // 1024} MB)")
            return None
        return self.rfile.read(int(tamanho))

    def corpo_json(self) -> dict | None:
        bruto = self.corpo(64 * 1024)
        if bruto is None:
            return None
        try:
            dados = json.loads(bruto or b"{}")
        except ValueError:
            dados = None
        if not isinstance(dados, dict):
            self.erro(400, "pedido inválido")
            return None
        return dados

    # ---- rotas

    def do_GET(self) -> None:
        caminho = urlsplit(self.path).path
        if caminho == "/saude":
            self.json({"ok": True})
        elif caminho == "/":
            pagina = (BASE / "pagina.html").read_bytes()
            self.responder(200, pagina, "text/html; charset=utf-8")
        elif caminho == "/api/estado":
            self.json({
                "ok": True,
                "logado": self.logado(),
                "ia": bool(os.environ.get("ANTHROPIC_API_KEY")),
                "drive": bool(DRIVE_WEBHOOK_URL and DRIVE_TOKEN),
            })
        else:
            self.erro(404, "não existe")

    do_HEAD = do_GET

    def do_PUT(self) -> None:
        achado = re.fullmatch(r"/api/catalogo/(riachuelo|renner)-feminino\.json", urlsplit(self.path).path)
        chave = self.headers.get("Authorization", "").removeprefix("Bearer ").strip()
        if not achado or not CATALOGO_TOKEN or not hmac.compare_digest(chave, CATALOGO_TOKEN):
            self.close_connection = True
            self.erro(404, "não existe")
            return
        bruto = self.corpo(CATALOGO_MAX)
        if bruto is None:
            return
        try:
            alvo = SITE.riachuelo if achado.group(1) == "riachuelo" else SITE.renner
            quantas = alvo.catalogo.trocar(json.loads(bruto))
        except ValueError as exc:
            self.erro(400, f"catálogo inválido: {exc}")
            return
        log(f"catálogo {achado.group(1)} recebido: {quantas} peças")
        self.json({"ok": True, "pecas": quantas})

    def do_POST(self) -> None:
        partes = urlsplit(self.path)
        caminho, query = partes.path, parse_qs(partes.query)
        if caminho == "/api/entrar":
            self.entrar()
            return
        if not self.logado():
            self.close_connection = True
            self.erro(401, "entre com a senha")
            return
        try:
            if caminho == "/api/buscar":
                self.buscar()
            elif caminho == "/api/etiqueta":
                self.etiqueta(query)
            elif caminho == "/api/enviar":
                self.enviar(query)
            elif caminho == "/api/sair":
                self.json({"ok": True}, extra={"Set-Cookie": f"{COOKIE}=; Path=/; Max-Age=0; HttpOnly; Secure; SameSite=Lax"})
            else:
                self.erro(404, "não existe")
        except busca.ErroBusca as exc:
            self.erro(502, str(exc))
        except ValueError as exc:
            self.erro(400, str(exc))
        except Exception as exc:  # um erro não previsto não pode derrubar a conexão sem resposta
            log(f"ERRO em {caminho}: {type(exc).__name__}: {exc}")
            self.erro(500, "erro inesperado no site")

    def entrar(self) -> None:
        dados = self.corpo_json()
        if dados is None:
            return
        quem = self.quem()
        if SITE.tentativas.bloqueado(quem):
            self.erro(429, "Muitas tentativas. Espere 10 minutos.")
            return
        if not hmac.compare_digest(str(dados.get("senha") or "").encode(), SENHA.encode()):
            SITE.tentativas.errou(quem)
            time.sleep(1)
            self.erro(401, "Senha errada.")
            return
        cookie = f"{COOKIE}={cookie_novo()}; Path=/; Max-Age={SESSAO_DIAS * 86400}; HttpOnly; Secure; SameSite=Lax"
        self.json({"ok": True}, extra={"Set-Cookie": cookie})

    def buscar(self) -> None:
        dados = self.corpo_json()
        if dados is None:
            return
        loja, texto = str(dados.get("loja") or ""), str(dados.get("numero") or "")[:600]
        if loja not in busca.LOJAS:
            raise ValueError("escolha a loja")
        resultado = SITE.buscar(loja, texto)
        resultado["no_drive"] = self.no_drive(resultado.get("ref") or "")
        self.json({"ok": True, **resultado})

    @staticmethod
    def no_drive(ref: str) -> list[str]:
        """Os nomes dos arquivos da pasta que já têm essa referência (para avisar da foto repetida)."""
        if not ref or not (DRIVE_WEBHOOK_URL and DRIVE_TOKEN):
            return []
        try:
            return [str(n) for n in drive("procurar", ref=ref).get("nomes") or []][:10]
        except busca.ErroBusca:
            return []

    def etiqueta(self, query: dict) -> None:
        loja = (query.get("loja") or [""])[0]
        tipo = (self.headers.get("Content-Type") or "").split(";")[0].strip().lower()
        if loja not in busca.LOJAS:
            raise ValueError("escolha a loja")
        if tipo not in {"image/jpeg", "image/png", "image/webp"}:
            raise ValueError("mande a foto da etiqueta em JPEG ou PNG")
        if not os.environ.get("ANTHROPIC_API_KEY"):
            self.erro(503, "A leitura da foto não está ligada. Digite o número da etiqueta.")
            return
        foto = self.corpo(ETIQUETA_MAX)
        if foto is None:
            return
        lido = ler_etiqueta(foto, tipo, loja)
        if not lido["legivel"] or not lido["numeros"]:
            self.json({"ok": True, "achou": False, "lido": lido, "aviso": "Não consegui ler o número nessa foto. Tente de mais perto ou digite o número."})
            return
        # A etiqueta tem mais de um número: tenta cada um até a loja reconhecer a peça.
        ultimo: dict | None = None
        for numero in lido["numeros"]:
            resultado = SITE.buscar(loja, numero)
            ultimo = ultimo or resultado
            if resultado["achou"]:
                resultado["tamanho"] = resultado.get("tamanho") or lido["tamanho"]
                resultado["no_drive"] = self.no_drive(resultado["ref"])
                self.json({"ok": True, **resultado, "lido": lido, "numero": numero})
                return
        assert ultimo is not None
        ultimo["tamanho"] = lido["tamanho"]
        ultimo["no_drive"] = self.no_drive(ultimo.get("ref") or "")
        self.json({"ok": True, **ultimo, "lido": lido, "numero": lido["numeros"][0]})

    def enviar(self, query: dict) -> None:
        nome = " ".join((query.get("nome") or [""])[0].split())[:120]
        tipo = (self.headers.get("Content-Type") or "").split(";")[0].strip().lower()
        if not re.fullmatch(r"\d{6,12}[ \w&.\-]*", nome):
            raise ValueError("o nome do arquivo tem de começar pela referência (só números)")
        if tipo not in TIPOS_DE_FOTO:
            raise ValueError("mande a foto em JPEG, PNG ou HEIC")
        foto = self.corpo(FOTO_MAX)
        if foto is None:
            return
        if not foto:
            raise ValueError("a foto veio vazia")
        salvo = drive("salvar", nome=nome, tipo=tipo, dados=base64.standard_b64encode(foto).decode())
        log(f"salvo no Drive: {nome} ({len(foto) // 1024} KB)")
        self.json({"ok": True, "nome": salvo.get("nome", nome), "url": salvo.get("url", "")})


def main() -> None:
    if len(SENHA) < 8:
        sys.exit("Defina a variável SENHA (8 caracteres ou mais): sem ela o site não sobe.")
    for nome, valor in (("DRIVE_WEBHOOK_URL", DRIVE_WEBHOOK_URL), ("DRIVE_TOKEN", DRIVE_TOKEN), ("ANTHROPIC_API_KEY", os.environ.get("ANTHROPIC_API_KEY"))):
        if not valor:
            log(f"aviso: {nome} vazia")
    threading.Thread(target=SITE.renner.catalogo.dados, daemon=True).start()  # já deixa o catálogo em memória
    servidor = http.server.ThreadingHTTPServer(("0.0.0.0", PORTA), Pedido)
    servidor.daemon_threads = True
    log(f"site de fotos na porta {PORTA}")
    servidor.serve_forever()


if __name__ == "__main__":
    main()
