FROM python:3.12-slim

WORKDIR /app

# Dependências primeiro: o Docker reaproveita essa camada enquanto o requirements.txt não mudar
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

# Usuário sem privilégios (a API não precisa rodar como root) e pasta do banco SQLite
RUN useradd -m app && mkdir /data && chown app:app /data
USER app

ENV PORT=5000
EXPOSE 5000

HEALTHCHECK --interval=30s --timeout=5s --start-period=10s \
  CMD python -c "import os,urllib.request; urllib.request.urlopen('http://127.0.0.1:%s/' % os.environ.get('PORT','5000'))"

# Cria as tabelas (não mexe nas que já existem) e sobe a API com o gunicorn
CMD ["sh", "-c", "python models.py && gunicorn -b 0.0.0.0:${PORT} main:app"]
