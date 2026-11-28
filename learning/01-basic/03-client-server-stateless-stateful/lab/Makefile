# Opsional (Linux/Mac/WSL). Pengguna Windows: jalankan perintah docker compose di README.
.PHONY: up uji test down

up:
	docker compose up -d --build --wait

uji:
	docker compose run --rm --no-deps alat uji.py --pembeli 20 --barang 5

test:
	docker compose up -d --build --wait
	docker compose run --rm --no-deps alat smoke_test.py
	docker compose down -v

down:
	docker compose down -v
