# Butuh: Docker, kind (https://kind.sigs.k8s.io), dan kubectl. Lihat README Langkah 1.
.PHONY: cluster build apply test down

cluster:
	kind create cluster --name toko --config kind.yaml

build:
	docker build -t toko:v1 .
	kind load docker-image toko:v1 --name toko

apply:
	kubectl apply -f k8s/deployment.yaml -f k8s/service.yaml
	kubectl rollout status deployment/toko --timeout=120s

test: build apply
	curl -sf http://127.0.0.1:8080/ && echo && echo "smoke test LULUS"

down:
	kind delete cluster --name toko
