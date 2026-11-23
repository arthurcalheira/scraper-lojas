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
import os
import shlex
import subprocess
import sys
import threading
import time
from datetime import datetime, timedelta
from pathlib import Path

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
        else:
            for m in mensagens[-5:]:
                log(f"  {m}")
            log(f"FALHOU: {nome} (arquivo anterior mantido)")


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
