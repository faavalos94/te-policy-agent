FROM python:3.14-slim

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

RUN useradd appuser && mkdir -p data && chown appuser data
USER appuser

CMD ["fastapi", "run", "app/main.py", "--host", "0.0.0.0", "--port", "8000"]
