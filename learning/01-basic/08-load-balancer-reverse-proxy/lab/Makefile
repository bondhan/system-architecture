# Opsional (Linux/Mac/WSL). Pengguna Windows: jalankan perintah docker compose di README.
.PHONY: up beban test down

up:
	docker compose up -d --build --wait

beban:
	docker compose run --rm --no-deps alat beban.py

test:
	docker compose up -d --build --wait
	docker compose run --rm --no-deps alat smoke_test.py
	docker compose down -v

down:
	docker compose down -v
