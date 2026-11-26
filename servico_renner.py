#!/usr/bin/env python3
"""Serviço da Renner para o Easypanel (Docker).

A Renner bloqueia a listagem para o IP do VPS principal, então só ela roda aqui.
Coleta as linhas de urls_renner.txt ao subir e depois a cada hora no minuto MINUTO,
e serve a pasta de saída por HTTP na porta PORTA (só leitura). O VPS principal
baixa os arquivos daqui.
"""
from __future__ import annotations

import functools
import http.server
import json
import os
import re
import shlex
import subprocess
import sys
import threading
import time
from datetime import datetime, timedelta
from io import BytesIO
from pathlib import Path

import requests as req

BASE = Path(__file__).resolve().parent
SAIDA = BASE / "saida"
TMP = BASE / "tmp"  # mesmo disco da SAIDA, para os.replace ser atômico
PORTA = int(os.environ.get("PORTA", "8000"))
MINUTO = int(os.environ.get("MINUTO", "45"))
LIMITE_SEG = 40 * 60


def log(msg: str) -> None:
    print(f"[{datetime.now():%Y-%m-%d %H:%M:%S}] {msg}", flush=True)


def coletas() -> list[tuple[str, str, list[str]]]:
    itens = []
    for linha in (BASE / "urls_renner.txt").read_text(encoding="utf-8").splitlines():
        partes = shlex.split(linha, comments=True)
        if len(partes) >= 2:
            itens.append((partes[0], partes[1], partes[2:]))
    return itens


def rodar() -> None:
    SAIDA.mkdir(exist_ok=True)
    TMP.mkdir(exist_ok=True)
    for nome, url, extra in coletas():
        log(f"--- {nome}")
        cmd = [sys.executable, str(BASE / "scraper.py"), url, *extra, "--format", "both", "--output", str(TMP / nome)]
        try:
            r = subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True, timeout=LIMITE_SEG)
            ok, mensagens = r.returncode == 0, r.stderr.strip().splitlines()
        except subprocess.TimeoutExpired:
            ok, mensagens = False, [f"passou de {LIMITE_SEG // 60} minutos"]
        if ok:
            for ext in ("json", "txt"):
                os.replace(TMP / f"{nome}.{ext}", SAIDA / f"{nome}.{ext}")
            resumo = next((m for m in reversed(mensagens) if "produtos" in m), "")
            log(f"ok: {nome}.json — {resumo.strip()}")
            baixar_fotos_renner(SAIDA / f"{nome}.json")
        else:
            for m in mensagens[-5:]:
                log(f"  {m}")
            log(f"FALHOU: {nome} (arquivo anterior mantido)")


FOTO_MAX_LADO = 512
FOTO_QUALIDADE = 80


def foto_key_renner(url: str) -> str | None:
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


def redimensionar_foto(data: bytes) -> bytes:
    from PIL import Image
    img = Image.open(BytesIO(data))
    if img.mode in ("RGBA", "P", "LA"):
        img = img.convert("RGB")
    w, h = img.size
    if max(w, h) > FOTO_MAX_LADO:
        ratio = FOTO_MAX_LADO / max(w, h)
        img = img.resize((round(w * ratio), round(h * ratio)), Image.LANCZOS)
    buf = BytesIO()
    img.save(buf, format="JPEG", quality=FOTO_QUALIDADE, optimize=True)
    return buf.getvalue()


def baixar_fotos_renner(json_path: Path, timeout: float = 1800) -> None:
    """Baixa fotos de produtos Renner via requests (funciona no IP do Easypanel)."""
    try:
        feed = json.loads(json_path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        log(f"[fotos] erro ao ler JSON: {exc}")
        return

    fotos_dir = SAIDA / "fotos" / "renner"
    fotos_dir.mkdir(parents=True, exist_ok=True)

    existentes = {f.stem for f in fotos_dir.glob("*.jpg")}
    tarefas = []
    for p in feed.get("products") or []:
        img = p.get("image")
        url = p.get("url", "")
        if not img:
            continue
        key = foto_key_renner(url)
        if key and key not in existentes:
            tarefas.append((key, img))

    if not tarefas:
        log(f"[fotos] renner: 0 fotos novas (total em disco: {len(existentes)})")
        # Atualizar manifesto mesmo sem novas
        manifest = sorted(f.name for f in fotos_dir.glob("*.jpg"))
        (SAIDA / "fotos-renner-manifest.txt").write_text("\n".join(manifest) + "\n")
        return

    log(f"[fotos] renner: {len(tarefas)} fotos novas para baixar (em disco: {len(existentes)})")
    ok = fail = 0
    inicio = time.time()
    sess = req.Session()
    sess.headers["User-Agent"] = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
    for key, img_url in tarefas:
        if time.time() - inicio > timeout:
            restante = len(tarefas) - ok - fail
            log(f"[fotos] timeout ({timeout:.0f}s) — {restante} fotos ficam para a proxima rodada")
            break
        try:
            r = sess.get(img_url, timeout=10)
            if r.status_code == 200 and len(r.content) > 100:
                data = redimensionar_foto(r.content)
                (fotos_dir / f"{key}.jpg").write_bytes(data)
                ok += 1
            else:
                fail += 1
                if fail <= 5:
                    log(f"  ! foto {key}: HTTP {r.status_code}")
        except Exception as exc:
            fail += 1
            if fail <= 5:
                log(f"  ! foto {key}: {exc}")
        time.sleep(0.1)
    sess.close()
    log(f"[fotos] renner: {ok} baixadas, {fail} falhas")

    # Manifesto: lista de todas as fotos em disco
    manifest = sorted(f.name for f in fotos_dir.glob("*.jpg"))
    (SAIDA / "fotos-renner-manifest.txt").write_text("\n".join(manifest) + "\n")
    log(f"[fotos] manifesto atualizado: {len(manifest)} fotos")


def servir() -> None:
    SAIDA.mkdir(exist_ok=True)
    handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=str(SAIDA))
    servidor = http.server.ThreadingHTTPServer(("0.0.0.0", PORTA), handler)
    log(f"servindo {SAIDA} na porta {PORTA}")
    servidor.serve_forever()


def proxima_execucao(agora: datetime) -> datetime:
    alvo = agora.replace(minute=MINUTO, second=0, microsecond=0)
    return alvo if alvo > agora else alvo + timedelta(hours=1)


def main() -> None:
    threading.Thread(target=servir, daemon=True).start()
    while True:
        rodar()
        alvo = proxima_execucao(datetime.now())
        log(f"próxima coleta às {alvo:%H:%M}")
        time.sleep(max(0, (alvo - datetime.now()).total_seconds()))


if __name__ == "__main__":
    main()
