# 🌿 Lihat Kebunku (AgroGuard Pi)

**Sistem Mitigasi Kelembapan, Hama Malam Hari, dan Pemantauan Pertumbuhan Pangan Berbasis *Edge Computing* Raspberry Pi & PostgreSQL/Supabase**

Proyek ini dikembangkan untuk mata kuliah **Praktikum Pemrograman Dasar** — Program Studi Informatika, **Institut Teknologi Nasional Bandung (Itenas)**.

---

## 📖 Deskripsi Singkat

**Lihat Kebunku (AgroGuard Pi)** adalah purwarupa *Smart Agri-Storage & Nursery* dengan arsitektur **100% kering (*Dry Setup*)** dan ***Offline-First Local Server*** (SQLite lokal sebagai default; Supabase PostgreSQL opsional memerlukan internet) untuk melindungi area persemaian bibit tanaman serta penyimpanan hasil panen (beras/gabah/biji-bijian) dari dua ancaman utama:

1. **Jamur akibat kelembapan tinggi:** Menggunakan sensor DHT22 dan algoritma *Moving Trend* (struktur data `list` Python) untuk membuka ventilasi lebih awal ($45^\circ$) saat kelembapan naik cepat ($\ge 3\%$ dalam 5 sampel terakhir), serta menyalakan kipas *exhaust* + membuka ventilasi penuh ($90^\circ$) saat kelembapan $> 70\%$ RH atau suhu $> 32^\circ\text{C}$.
2. **Serangan hama malam hari:** Menggunakan kombinasi sensor PIR dan Ultrasonik HC-SR04 pada celah masuk dengan filter **Mode Terkunci**. Saat hama terdeteksi di malam hari (`18:00–05:59`), sistem menyalakan **LED UV-A 395 nm**, **Vibration Motor** pada alas penyimpanan, **Active Buzzer**, serta mengambil foto bukti lokal menggunakan **`fswebcam`**.

Seluruh data sensor dan catatan fase pertumbuhan disimpan ke **SQLite lokal** secara default atau **PostgreSQL di Supabase** bila diaktifkan. Data dapat dipantau serta dikendalikan secara dua arah melalui **Web Dashboard (Flask)**.

---

## ✨ Fitur Utama

- **100% Dry Setup:** Seluruh rangkaian elektronik berada di lingkungan kering sehingga aman untuk perangkat Raspberry Pi pinjaman.
- **Offline-First Edge Server:** Server web (Flask), SQLite lokal, dan penyimpanan foto bukti berjalan di jaringan lokal tanpa internet. Supabase PostgreSQL tersedia sebagai opsi saat koneksi internet tersedia.
- **Algoritma Mitigasi Preventif (*Moving Trend*):** Menghitung laju kenaikan kelembapan dari 5 sampel terakhir untuk membuka ventilasi lebih awal sebelum jamur tumbuh.
- **Pengusiran Hama Multi-Indra + Kamera Ringan:** Kombinasi cahaya UV-A 395 nm (malam hari), getaran alas (*vibration motor*), suara (*active buzzer*), dan tangkapan foto bukti otomatis via `fswebcam` (ringan tanpa beban OpenCV).
- **Database PostgreSQL/Supabase + Fallback SQLite:** Default memakai SQLite lokal (`agroguard_local.db`); koneksi PostgreSQL Supabase dipakai jika `USE_SUPABASE=True` dan `DATABASE_URL` tersedia.
- **Web Dashboard Dua Arah & REST API (CORS Aktif):** Pantau suhu/kelembapan *real-time*, ubah *Mode Terkunci*, aktifkan *Simulasi Malam*, lakukan *Manual Override* aktuator, dan catat progres pertumbuhan harian.
- **Mode Simulasi Otomatis:** Program tetap bisa dijalankan penuh di laptop tanpa perangkat keras Raspberry Pi.

---

## 📂 Struktur Folder

```text
kebunku/
├── README.md                        # Dokumentasi utama proyek
├── .gitignore                       # Daftar file/folder yang diabaikan Git
├── backend/                         # Server Python, logika mitigasi, GPIO, & database
│   ├── .env                         # Konfigurasi lokal (diabaikan Git)
│   ├── .env.example                 # Template konfigurasi untuk anggota tim
│   ├── requirements.txt             # Daftar dependensi Python
│   ├── main.py                      # Program utama (3 Thread: Sensor, Kamera, Flask API)
│   ├── hardware.py                  # Kontrol sensor & aktuator (Mode BCM + Simulasi)
│   ├── schema.sql                   # Skrip pembuatan schema & tabel PostgreSQL
│   └── agroguard_local.db           # Otomatis dibuat saat mode simulasi SQLite di laptop
└── frontend/                        # Antarmuka Web Dashboard
    ├── templates/
    │   └── index.html               # Halaman utama dashboard
    └── static/
        ├── style.css                # Styling tampilan dashboard
        ├── scripts.js               # Logika fetch API & interaksi tombol
        └── bukti_hama.jpg           # Otomatis terisi saat fitur kamera fswebcam aktif
```

---

## 🔌 Pemetaan Pin GPIO (Mode BCM — Blueprint 2)

| Komponen | Pin BCM | Pin Fisik | Fungsi & Catatan |
| :--- | :---: | :---: | :--- |
| **DHT22** | `GPIO 4` | 7 | Input suhu & kelembapan ($3.3\text{ V}$, pull-up $10\text{ k}\Omega$) |
| **PIR HC-SR501** | `GPIO 17` | 11 | Input deteksi gerak hama |
| **HC-SR04 (TRIG)** | `GPIO 23` | 16 | Output pulsa ultrasonik |
| **HC-SR04 (ECHO)** | `GPIO 24` | 18 | Input jarak celah (*wajib pembagi tegangan $1\text{ k}\Omega$ & $2\text{ k}\Omega$*) |
| **Relay Kipas 5V** | `GPIO 27` | 13 | Output kipas *exhaust* sirkulasi udara |
| **Servo SG90** | `GPIO 18` | 12 | Output PWM $50\text{ Hz}$ kisi ventilasi ($0^\circ$, $45^\circ$, $90^\circ$) |
| **LED UV-A 395 nm** | `GPIO 19` | 35 | Output pengusir hama malam (via driver transistor NPN) |
| **Vibration Motor** | `GPIO 26` | 37 | Output getaran alas ruang simpan (transistor NPN + dioda 1N4001) |
| **Buzzer Aktif** | `GPIO 22` | 15 | Output alarm peringatan |
| **LED Merah & Hijau** | `GPIO 5` & `6` | 29 & 31 | Output indikator bahaya & aman *(opsional)* |
| **Webcam USB** | Port USB | USB | Input tangkapan foto bukti hama via `fswebcam` *(opsional)* |

---

## ⚙️ Konfigurasi Lingkungan (`backend/.env`)

Salin file `backend/.env.example` menjadi `backend/.env`. SQLite lokal dipakai secara default. Untuk Supabase, aktifkan `USE_SUPABASE` dan isi `DATABASE_URL` dengan connection string dari proyek Supabase:

```env
USE_SUPABASE=False
DATABASE_URL=
```

- Biarkan `USE_SUPABASE=False` untuk mode lokal/offline dengan SQLite.
- Ubah ke `USE_SUPABASE=True` dan isi `DATABASE_URL` untuk memakai PostgreSQL Supabase. Jangan commit file `.env` atau membagikan connection string.

---

## 🌐 Ringkasan Endpoint REST API

Server Flask berjalan di port `5000` dengan `CORS` aktif untuk komunikasi *frontend* dan *backend*:

| Method | Endpoint | Fungsi |
| :--- | :--- | :--- |
| `GET` | `/api/status` | Mengambil data sensor *real-time*, status mitigasi, dan kondisi aktuator |
| `POST` | `/api/kontrol` | Mengubah `mode_terkunci`, `simulasi_malam`, `batas_kelembapan`, dan *Manual Override* |
| `GET` | `/api/harian` | Mengambil daftar riwayat progres pertumbuhan hari ke hari |
| `POST` | `/api/harian` | Menyimpan/memperbarui catatan fase pertumbuhan harian |

---

## 🚀 Cara Instalasi & Menjalankan

### 1. Uji Coba di Laptop Windows (Mode Simulasi)

```powershell
# Buat dan aktifkan virtual environment
python -m venv venv
.\venv\Scripts\Activate.ps1

# Install dependensi dari requirements.txt
pip install -r backend/requirements.txt

# (Opsional) Uji modul hardware dalam mode simulasi
python backend/hardware.py

# Jalankan program utama
python backend/main.py
```

Buka browser dan akses: **`http://127.0.0.1:5000`** (atau `/api/status` untuk cek data JSON).

### 2. Menjalankan di Raspberry Pi (Hardware Lengkap)

```bash
# Update sistem dan install paket pendukung (kamera ringan & GPIO)
sudo apt update
sudo apt install -y python3-pip libgpiod2 fswebcam

# Install pustaka Python utama & hardware
pip install -r backend/requirements.txt
pip install RPi.GPIO adafruit-circuitpython-dht
# Catatan: Khusus Raspberry Pi 5, gunakan 'pip install rpi-lgpio' sebagai pengganti RPi.GPIO

# Untuk Supabase, atur USE_SUPABASE=True dan DATABASE_URL di backend/.env.
# Schema dan tabel dibuat otomatis saat backend pertama kali berjalan.
python3 backend/main.py
```

> **Catatan Keselamatan Hardware:** Pastikan jalur **ECHO** sensor HC-SR04 sudah melewati resistor pembagi tegangan $1\text{ k}\Omega$ dan $2\text{ k}\Omega$ agar tegangan sinyal turun aman ke $\approx 3.3\text{ V}$ sebelum masuk ke `GPIO 24`.

---

## 👥 Tim Pengembang

| Nama | NIM | Peran |
| :--- | :---: | :--- |
| **Nurizki** | `15-2025-035` | Backend Python, Multithreading, & API |
| **Ferdian Rayhan** | `15-2025-021` | Hardware Wiring, Maket Fisik, QA & Kalibrasi |
| **Farell Muhammad Rasaki** | `15-2025-003` | Database PostgreSQL/Supabase, Frontend Web Dashboard, & Dokumentasi |

---

## 🌍 Keterkaitan dengan SDGs

- **SDG 2 (*Zero Hunger*):** Menjaga keberhasilan persemaian bibit dan kualitas stok pangan pascapanen.
- **SDG 12 (*Responsible Consumption and Production*):** Menekan *food loss* serta mengganti pestisida kimia dengan mitigasi fisik (UV-A, getaran, sirkulasi udara).
- **SDG 15 (*Life on Land*):** Mendukung ekosistem budidaya daratan yang sehat dan terpantau.
- **SDG 9 (*Industry, Innovation, and Infrastructure*):** Inovasi infrastruktur pertanian cerdas berbiaya terjangkau berbasis *open-source*.