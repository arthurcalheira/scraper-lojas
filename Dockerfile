# Serviço da Renner (Easypanel). Só requests/bs4: a Renner não precisa de navegador.
FROM python:3.12-slim

RUN apt-get update && apt-get install -y --no-install-recommends tzdata \
    && rm -rf /var/lib/apt/lists/*
# Porta 80: é para onde o domínio padrão do Easypanel encaminha.
ENV TZ=America/Sao_Paulo PYTHONUNBUFFERED=1 PORTA=80

WORKDIR /app
RUN pip install --no-cache-dir "requests>=2.31" "beautifulsoup4>=4.12" "Pillow>=10.0"
COPY scraper.py servico_renner.py urls_renner.txt ./

EXPOSE 80
CMD ["python", "servico_renner.py"]
