# Opsional (Linux/Mac/WSL). Pengguna Windows biasa: jalankan perintah docker compose di README.
.PHONY: up load test down

up:
	docker compose up -d --build --wait

load:
	docker compose run --rm --no-deps loadtest loadtest.py --concurrency 20 --duration 8 --repeat 3

test:
	docker compose up -d --build --wait
	docker compose run --rm --no-deps loadtest smoke_test.py
	docker compose down -v

down:
	docker compose down -v
