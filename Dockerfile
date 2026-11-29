FROM python:3.12-slim

WORKDIR /opt/medifair
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt && useradd --no-create-home medifair
COPY app app
COPY public public
USER medifair
EXPOSE 8080
CMD ["sh", "-c", "exec python -m uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8080}"]
