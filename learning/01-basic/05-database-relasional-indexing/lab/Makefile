# Opsional (Linux/Mac/WSL). Pengguna Windows: jalankan perintah docker compose di README.
.PHONY: up isi test down

up:
	docker compose up -d --wait
	docker compose build alat

isi:
	docker compose run --rm --no-deps alat isi.py

test:
	docker compose up -d --wait
	docker compose build alat
	docker compose run --rm --no-deps alat smoke_test.py
	docker compose down -v

down:
	docker compose down -v
