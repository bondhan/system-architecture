# Opsional (Linux/Mac/WSL). Pengguna Windows: jalankan perintah docker compose di README.
.PHONY: test bench down

test:
	docker compose build alat
	docker compose run --rm alat bench pebble 20000
	docker compose run --rm alat minilsm
	docker compose down -v

bench:
	docker compose build alat
	for e in bbolt pebble pebble-kompaksi; do docker compose run --rm alat bench $$e; done

down:
	docker compose down -v
