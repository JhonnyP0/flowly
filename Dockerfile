# Lekki obraz z Pythonem
FROM python:3.12-slim

# Python nie tworzy plików .pyc i od razu wypisuje logi (bez buforowania)
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

# Strefy czasowe – bez tego kontener liczy czas w UTC, a nie polskim
RUN apt-get update && apt-get install -y --no-install-recommends tzdata && rm -rf /var/lib/apt/lists/*

# Najpierw same zależności – Docker zapamięta tę warstwę i nie będzie
# instalował wszystkiego od nowa przy każdej zmianie w kodzie
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

# Aplikacja nie działa jako root – jeśli ktoś ją przejmie, ma mniej uprawnień.
# Folder /data to miejsce na bazę (podpięty jako wolumen w docker-compose.yml).
RUN useradd --create-home flowly && mkdir /data && chown flowly /data
USER flowly

EXPOSE 8000

# Gunicorn to serwer do uruchamiania aplikacji Flask „na serio”
# (wbudowany serwer Flaska służy tylko do developmentu)
CMD ["gunicorn", "--bind", "0.0.0.0:8000", "--workers", "2", "app:app"]
