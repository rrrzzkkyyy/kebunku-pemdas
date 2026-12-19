CREATE SCHEMA IF NOT EXISTS kebunku;

CREATE TABLE IF NOT EXISTS kebunku.log_sensor_mitigasi (
    id BIGSERIAL PRIMARY KEY,
    waktu TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    suhu REAL NOT NULL,
    kelembapan REAL NOT NULL,
    tren_naik REAL DEFAULT 0.0,
    waktu_malam BOOLEAN NOT NULL,
    terdeteksi_hama BOOLEAN NOT NULL,
    status_uv VARCHAR(10) NOT NULL,
    status_getaran VARCHAR(10) NOT NULL,
    status_kipas VARCHAR(10) NOT NULL,
    sudut_servo INT DEFAULT 0
);

CREATE TABLE IF NOT EXISTS kebunku.progres_pertumbuhan_harian (
    hari_ke INT PRIMARY KEY,
    tanggal DATE NOT NULL,
    fase_pertumbuhan VARCHAR(60) NOT NULL,
    rata_suhu_harian REAL NOT NULL,
    rata_kelembapan_harian REAL NOT NULL,
    total_gangguan_hama INT DEFAULT 0,
    catatan_kondisi TEXT
);