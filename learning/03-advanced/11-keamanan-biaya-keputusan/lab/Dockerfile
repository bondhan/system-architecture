FROM golang:1.23.4-alpine AS bangun
WORKDIR /src
COPY go.mod go.sum ./
RUN go mod download
COPY cmd ./cmd
RUN CGO_ENABLED=0 go build -o /out/svc ./cmd/svc && CGO_ENABLED=0 go build -o /out/alat ./cmd/alat

FROM alpine:3.20.3
RUN adduser -D -u 10001 lab && mkdir /sertifikat && chown lab /sertifikat
COPY --from=bangun /out/ /usr/local/bin/
USER lab
