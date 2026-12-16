CREATE DATABASE IF NOT EXISTS db_agroguard;
USE db_agroguard;

CREATE TABLE IF NOT EXISTS log_sensor_mitigasi (
    id INT AUTO_INCREMENT PRIMARY KEY,
    waktu DATETIME NOT NULL,
    suhu FLOAT NOT NULL,
    kelembapan FLOAT NOT NULL,
    tren_naik FLOAT DEFAULT 0.0,
    waktu_malam BOOLEAN NOT NULL,
    terdeteksi_hama BOOLEAN NOT NULL,
    status_uv VARCHAR(10) NOT NULL,
    status_getaran VARCHAR(10) NOT NULL,
    status_kipas VARCHAR(10) NOT NULL,
    sudut_servo INT DEFAULT 0
);

CREATE TABLE IF NOT EXISTS progres_pertumbuhan_harian (
    hari_ke INT PRIMARY KEY,
    tanggal DATE NOT NULL,
    fase_pertumbuhan VARCHAR(60) NOT NULL,
    rata_suhu_harian FLOAT NOT NULL,
    rata_kelembapan_harian FLOAT NOT NULL,
    total_gangguan_hama INT DEFAULT 0,
    catatan_kondisi TEXT
);