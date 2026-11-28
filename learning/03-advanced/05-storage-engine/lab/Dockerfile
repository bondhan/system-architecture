FROM golang:1.23.4-alpine AS bangun
WORKDIR /src
COPY go.mod go.sum ./
RUN go mod download
COPY cmd ./cmd
RUN CGO_ENABLED=0 go build -o /out/bench ./cmd/bench && CGO_ENABLED=0 go build -o /out/minilsm ./cmd/minilsm

FROM alpine:3.20.3
RUN adduser -D -u 10001 lab && mkdir /data && chown lab /data
COPY --from=bangun /out/ /usr/local/bin/
USER lab
