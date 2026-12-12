# 🌿 Lihat Kebunku (AgroGuard Pi)

**Sistem Mitigasi Kelembapan, Hama Malam Hari, dan Pemantauan Pertumbuhan Pangan Berbasis *Edge Computing* Raspberry Pi & MySQL**

Proyek ini dikembangkan untuk mata kuliah **Praktikum Pemrograman Dasar** — Program Studi Informatika, **Institut Teknologi Nasional Bandung (Itenas)**.

---

## 📖 Deskripsi Singkat

**Lihat Kebunku (AgroGuard Pi)** adalah purwarupa *Smart Agri-Storage & Nursery* dengan arsitektur **100% kering (*Dry Setup*)** untuk melindungi area persemaian bibit tanaman dan penyimpanan hasil panen (beras/gabah/biji-bijian) dari dua ancaman utama:

1. **Jamur akibat kelembapan tinggi:** Menggunakan sensor DHT22 dan algoritma *Moving Trend* untuk membuka ventilasi lebih awal ($45^\circ$) saat kelembapan naik cepat, serta menyalakan kipas *exhaust* + membuka ventilasi penuh ($90^\circ$) saat kelembapan $> 70\%$ RH atau suhu $> 32^\circ\text{C}$.
2. **Serangan hama malam hari:** Menggunakan kombinasi sensor PIR dan Ultrasonik HC-SR04 pada celah masuk dengan filter **Mode Terkunci**. Saat hama terdeteksi di malam hari (`18:00–05:59`), sistem menyalakan **LED UV-A 395 nm**, **Vibration Motor** pada alas penyimpanan, dan **Active Buzzer** secara bersamaan.

Seluruh data sensor dan catatan fase pertumbuhan hari ke hari disimpan ke database **MySQL (`db_agroguard`)** dan dapat dipantau serta dikendalikan secara dua arah melalui **Web Dashboard**.

---

## ✨ Fitur Utama

* **100% Dry Setup:** Seluruh rangkaian elektronik berada di lingkungan kering sehingga aman untuk perangkat Raspberry Pi pinjaman.
* **Algoritma Mitigasi Preventif (*Moving Trend*):** Menghitung laju kenaikan kelembapan dari 5 sampel terakhir untuk membuka ventilasi lebih awal sebelum jamur tumbuh.
* **Pengusiran Hama Multi-Indra:** Kombinasi cahaya UV-A 395 nm (malam hari), getaran alas (*vibration motor*), dan suara (*active buzzer*).
* **Database Relasional MySQL + Fallback SQLite:** Otomatis menggunakan SQLite lokal saat diuji di laptop Windows, dan MySQL/MariaDB saat berjalan di Raspberry Pi.
* **Web Dashboard Dua Arah:** Pantau suhu/kelembapan *real-time*, ubah *Mode Terkunci*, aktifkan *Simulasi Malam*, lakukan *Manual Override* aktuator, dan catat progres pertumbuhan harian.
* **Mode Simulasi Otomatis:** Program tetap bisa dijalankan penuh di laptop tanpa hardware Raspberry Pi.

---

## 📂 Struktur Folder

```text
kebunku/
├── README.md                 # Dokumentasi utama proyek
├── .gitignore                # Daftar file/folder yang diabaikan Git
├── backend/                  # Server Python, logika mitigasi, GPIO, & database
│   ├── .env                  # Konfigurasi lokal (MySQL, mode, dll.)
│   ├── .gitignore
│   ├── main.py               # Program utama (Multithreading + API Web)
│   ├── hardware.py           # Kontrol sensor & aktuator (Mode BCM)
│   └── schema.sql            # Skrip pembuatan database & tabel MySQL
└── frontend/                 # Antarmuka Web Dashboard
    ├── templates/
    │   └── index.html        # Halaman utama dashboard
    └── static/
        ├── style.css         # Styling tampilan dashboard
        └── scripts.js        # Logika fetch API & interaksi tombol
```

---

## 🔌 Pemetaan Pin GPIO (Mode BCM — Blueprint 2)

| Komponen | Pin BCM | Pin Fisik | Fungsi & Catatan |
| :--- | :---: | :---: | :--- |
| **DHT22** | `GPIO 4` | 7 | Input suhu & kelembapan (3.3V, pull-up $10\text{ k}\Omega$) |
| **PIR HC-SR501** | `GPIO 17` | 11 | Input deteksi gerak hama |
| **HC-SR04 (TRIG)** | `GPIO 23` | 16 | Output pulsa ultrasonik |
| **HC-SR04 (ECHO)** | `GPIO 24` | 18 | Input jarak celah (*wajib pembagi tegangan $1\text{ k}\Omega$ & $2\text{ k}\Omega$*) |
| **Relay Kipas 5V** | `GPIO 27` | 13 | Output kipas *exhaust* sirkulasi udara |
| **Servo SG90** | `GPIO 18` | 12 | Output PWM 50 Hz kisi ventilasi ($0^\circ$, $45^\circ$, $90^\circ$) |
| **LED UV-A 395 nm** | `GPIO 19` | 35 | Output pengusir hama malam (via driver transistor NPN) |
| **Vibration Motor** | `GPIO 26` | 37 | Output getaran alas ruang simpan (transistor NPN + dioda) |
| **Buzzer Aktif** | `GPIO 22` | 15 | Output alarm peringatan |
| **LED Merah & Hijau** | `GPIO 5` & `6` | 29 & 31 | Output indikator bahaya & aman *(opsional)* |
| **Webcam USB** | Port USB | USB | Input tangkapan foto bukti hama *(opsional)* |

---

## ⚙️ Konfigurasi Lingkungan (`backend/.env`)

Buat atau sesuaikan file `backend/.env` sebelum menjalankan program:

```env
USE_MYSQL=False
DB_HOST=127.0.0.1
DB_USER=agroguard
DB_PASSWORD=password123
DB_NAME=db_agroguard
```

* Ubah `USE_MYSQL=True` saat menjalankan di Raspberry Pi dengan server MariaDB/MySQL aktif.

---

## 🚀 Cara Instalasi & Menjalankan

### 1. Uji Coba di Laptop Windows (Mode Simulasi)

```bash
# Buat dan aktifkan virtual environment (opsional tapi disarankan)
python -m venv venv
venv\Scripts\activate

# Install dependensi dasar
pip install flask flask-cors python-dotenv mysql-connector-python

# Jalankan program utama
python backend/main.py
```

Buka browser dan akses: **`http://127.0.0.1:5000`**

### 2. Menjalankan di Raspberry Pi (Hardware Lengkap)

```bash
# Update sistem dan install paket pendukung
sudo apt update
sudo apt install -y python3-pip libgpiod2 mariadb-server fswebcam

# Install pustaka Python
pip install flask flask-cors python-dotenv mysql-connector-python RPi.GPIO adafruit-circuitpython-dht

# Impor skema database MySQL
sudo mysql < backend/schema.sql

# Jalankan program utama
python3 backend/main.py
```

> **Catatan Keselamatan Hardware:** Pastikan jalur **ECHO** sensor HC-SR04 sudah melewati resistor pembagi tegangan $1\text{ k}\Omega$ dan $2\text{ k}\Omega$ agar tegangan sinyal turun aman ke $\approx 3.3\text{ V}$ sebelum masuk ke `GPIO 24`.

---

## 👥 Tim Pengembang

| Nama | NIM | Peran |
| :--- | :---: | :--- |
| **Nurizki** | `15-2025-035` | Ketua, Backend Python, Multithreading, & API |
| **Ferdian Rayhan** | `15-2025-021` | Hardware Wiring, Maket Fisik, QA & Kalibrasi |
| **Farell Muhammad Rasaki** | `15-2025-003` | Database MySQL, Frontend Web Dashboard, & Dokumentasi |

---

## 🌍 Keterkaitan dengan SDGs

* **SDG 2 (*Zero Hunger*):** Menjaga keberhasilan persemaian bibit dan kualitas stok pangan pascapanen.
* **SDG 12 (*Responsible Consumption and Production*):** Menekan *food loss* serta mengganti pestisida kimia dengan mitigasi fisik (UV-A, getaran, sirkulasi udara).
* **SDG 15 (*Life on Land*):** Mendukung ekosistem budidaya daratan yang sehat dan terpantau.
* **SDG 9 (*Industry, Innovation, and Infrastructure*):** Inovasi infrastruktur pertanian cerdas berbiaya terjangkau berbasis *open-source*.