FROM golang:1.23.4-alpine AS bangun
WORKDIR /src
COPY go.mod ./
COPY cmd ./cmd
RUN CGO_ENABLED=0 go build -o /out/raft ./cmd/raft && CGO_ENABLED=0 go build -o /out/alat ./cmd/alat

FROM alpine:3.20.3
RUN adduser -D -u 10001 lab
COPY --from=bangun /out/ /usr/local/bin/
USER lab
