# Serviço da Renner (Easypanel). Só requests/bs4: a Renner não precisa de navegador.
FROM python:3.12-slim

RUN apt-get update && apt-get install -y --no-install-recommends tzdata \
    && rm -rf /var/lib/apt/lists/*
ENV TZ=America/Sao_Paulo PYTHONUNBUFFERED=1

WORKDIR /app
RUN pip install --no-cache-dir "requests>=2.31" "beautifulsoup4>=4.12"
COPY scraper.py servico_renner.py urls_renner.txt ./

EXPOSE 8000
CMD ["python", "servico_renner.py"]
