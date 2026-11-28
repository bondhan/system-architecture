# Opsional (Linux/Mac/WSL). Pengguna Windows: jalankan perintah docker compose di README.
.PHONY: up test down

up:
	docker compose up -d --build --wait db
	docker compose up -d pembayaran
	docker compose build alat

test: up
	docker compose run --rm --no-deps alat smoke
	docker compose down -v

down:
	docker compose down -v
