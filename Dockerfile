FROM python:3.13-slim

ENV PYTHONUNBUFFERED=1
WORKDIR /code

# Dépendances avant le code : tant que requirements_API.txt ne change pas, Docker réutilise cette couche
COPY requirements_API.txt .
RUN pip install --no-cache-dir -r requirements_API.txt

COPY api/ api/
COPY bandsintown_scraper/ bandsintown_scraper/
COPY models/ models/

RUN useradd --create-home appuser
USER appuser

EXPOSE 8080
CMD ["uvicorn", "api.app.main:app", "--host", "0.0.0.0", "--port", "8080"]
