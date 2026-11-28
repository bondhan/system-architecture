FROM python:3.12.7-slim-bookworm
WORKDIR /lab
# Sertifikat self-signed dibuat saat build, tidak pernah di-commit (BL-20).
RUN openssl req -x509 -newkey rsa:2048 -nodes -days 365 \
      -keyout key.pem -out cert.pem -subj "/CN=server" \
      -addext "subjectAltName=DNS:server,DNS:toxiproxy" 2>/dev/null
COPY server.py ./
CMD ["python", "server.py"]
