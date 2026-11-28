# Opsional (Linux/Mac/WSL). Pengguna Windows: jalankan perintah docker compose di README.
.PHONY: up test down

up:
	docker compose up -d --build --wait

test:
	docker compose up -d --build --wait
	docker compose run --rm --no-deps klien smoke_test.sh
	docker compose down -v

down:
	docker compose down -v
