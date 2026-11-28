-- Tiga "service" dengan database terpisah (di satu server Postgres demi hemat RAM).
CREATE DATABASE bayar;
CREATE DATABASE kursi;
CREATE DATABASE pesanan;
CREATE DATABASE notif;

\c bayar
CREATE TABLE saldo (pengguna text PRIMARY KEY, saldo int NOT NULL CHECK (saldo >= 0));
CREATE TABLE pembayaran (pesanan text PRIMARY KEY, pengguna text NOT NULL, jumlah int NOT NULL, status text NOT NULL);

\c kursi
CREATE TABLE kursi (id int PRIMARY KEY, pesanan text);
CREATE TABLE outbox (id bigserial PRIMARY KEY, pesanan text NOT NULL, kursi int NOT NULL,
                     terkirim boolean NOT NULL DEFAULT false, dibuat timestamptz NOT NULL DEFAULT now());

\c pesanan
CREATE TABLE saga (pesanan text PRIMARY KEY, pengguna text NOT NULL, kursi int NOT NULL,
                   status text NOT NULL, diubah timestamptz NOT NULL DEFAULT now());

\c notif
CREATE TABLE semua (pesanan text NOT NULL, kursi int NOT NULL, diterima timestamptz NOT NULL DEFAULT now());
CREATE TABLE unik (pesanan text PRIMARY KEY, kursi int NOT NULL);
