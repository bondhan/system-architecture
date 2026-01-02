.PHONY: default test build

OS := $(shell uname)
VERSION ?= 1.0.0
APPNAME := modular-monolith

default: unit-test build run

build:
	mkdir -p bin
	@echo "Setup ${APPNAME}"
ifeq ($(OS), Linux)
	@echo "Build ${APPNAME}..."
	GOOS=linux  go build -ldflags "-s -w -X main.Version=$(VERSION)" -o ./bin/$(APPNAME) main.go
else
	@echo "Build $(OS)"
	go build -ldflags "-s -w -X main.Version=$(VERSION)" -o ./bin/$(APPNAME) main.go
endif
ifeq ($(OS) ,Darwin)
	@echo "Build ${APPNAME}..."
	GOOS=darwin go build -ldflags "-X main.Version=$(VERSION)" -o ./bin/$(APPNAME) main.go
endif
ifeq ($(OS),Windows_NT)
	GOOS=windows GOARCH=amd64 go build -o ./bin/$(APPNAME).exe main.go
endif
	@echo "Succesfully Build for ${OS} version:= ${VERSION}"

# Test Packages

unit-test:
	@CGO_ENABLED=1 go test -race -count=1 -v --cover ./...

run:
	./bin/$(APPNAME)