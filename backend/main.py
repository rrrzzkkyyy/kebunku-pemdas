import os
import time
import shutil
import sqlite3
import subprocess
import threading
from datetime import datetime
from dotenv import load_dotenv
from flask import Flask, jsonify, request, render_template
from flask_cors import CORS
from hardware import HardwareController

try:
    import psycopg2
    PSYCOPG2_AVAILABLE = True
except ImportError:
    PSYCOPG2_AVAILABLE = False

# ==========================================================
# KONFIGURASI PATH & ENVIRONMENT (.env)
# ==========================================================
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
FRONTEND_DIR = os.path.abspath(os.path.join(BASE_DIR, "..", "frontend"))
TEMPLATE_DIR = os.path.join(FRONTEND_DIR, "templates")
STATIC_DIR = os.path.join(FRONTEND_DIR, "static")

os.makedirs(STATIC_DIR, exist_ok=True)
FOTO_BUKTI_PATH = os.path.join(STATIC_DIR, "bukti_hama.jpg")

load_dotenv(os.path.join(BASE_DIR, ".env"))

BATAS_KELEMBAPAN_DEFAULT = 70.0   # % RH
BATAS_SUHU_MAX = 32.0             # °C
KENAIKAN_TREN_PREVENTIF = 3.0     # Kenaikan % RH dalam 5 sampel terakhir
BATAS_JARAK_CELAH = 15.0          # cm

USE_SUPABASE = os.getenv("USE_SUPABASE", "False").lower() == "true"
DATABASE_URL = os.getenv("DATABASE_URL", "")
SQLITE_DB = os.path.join(BASE_DIR, "agroguard_local.db")

# ==========================================================
# STATE BERSAMA ANTAR-THREAD
# ==========================================================
stop_event = threading.Event()
hama_trigger_event = threading.Event()
state_lock = threading.Lock()
hw = HardwareController()

state = {
    "waktu": "-",
    "suhu": 0.0,
    "kelembapan": 0.0,
    "tren_naik": 0.0,
    "jarak_celah": 30.0,
    "gerakan_pir": False,
    "waktu_malam": False,
    "status_udara": "UDARA_NORMAL",
    "status_hama": "AMAN",
    "kipas_on": False,
    "sudut_servo": 0,
    "uv_on": False,
    "getar_on": False,
    "buzzer_on": False,
    # Pengaturan dinamis dari Web Dashboard
    "batas_kelembapan": BATAS_KELEMBAPAN_DEFAULT,
    "mode_terkunci": True,
    "simulasi_malam": False,
    "manual_override": False,
    "manual_kipas": False,
    "manual_servo": 0,
    "manual_uv": False,
    "manual_getar": False,
    "manual_buzzer": False,
    # Progres pertumbuhan harian
    "hari_ke": 1,
    "fase_pertumbuhan": "Perkecambahan & Penyimpanan Awal",
    "total_gangguan_harian": 0,
    "catatan_kondisi": "Sistem baru dimulai.",
}


# ==========================================================
# FUNGSI DATABASE (Supabase PostgreSQL + Fallback SQLite)
# ==========================================================
def get_db_connection():
    if USE_SUPABASE and PSYCOPG2_AVAILABLE and DATABASE_URL:
        try:
            return psycopg2.connect(DATABASE_URL), "postgres"
        except Exception as e:
            print(f"[DB] Gagal koneksi Supabase ({e}), beralih ke SQLite lokal.")
    return sqlite3.connect(SQLITE_DB, check_same_thread=False), "sqlite"


def inisialisasi_database():
    conn, db_type = get_db_connection()
    cursor = conn.cursor()
    try:
        if db_type == "postgres":
            cursor.execute("CREATE SCHEMA IF NOT EXISTS kebunku;")
            cursor.execute("""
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
            """)
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS kebunku.progres_pertumbuhan_harian (
                    hari_ke INT PRIMARY KEY,
                    tanggal DATE NOT NULL,
                    fase_pertumbuhan VARCHAR(60) NOT NULL,
                    rata_suhu_harian REAL NOT NULL,
                    rata_kelembapan_harian REAL NOT NULL,
                    total_gangguan_hama INT DEFAULT 0,
                    catatan_kondisi TEXT
                );
            """)
            print("[DB] Terhubung ke Supabase PostgreSQL (schema: kebunku).")
        else:
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS log_sensor_mitigasi (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    waktu TEXT NOT NULL,
                    suhu REAL NOT NULL,
                    kelembapan REAL NOT NULL,
                    tren_naik REAL DEFAULT 0.0,
                    waktu_malam INTEGER NOT NULL,
                    terdeteksi_hama INTEGER NOT NULL,
                    status_uv TEXT NOT NULL,
                    status_getaran TEXT NOT NULL,
                    status_kipas TEXT NOT NULL,
                    sudut_servo INTEGER DEFAULT 0
                )
            """)
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS progres_pertumbuhan_harian (
                    hari_ke INTEGER PRIMARY KEY,
                    tanggal TEXT NOT NULL,
                    fase_pertumbuhan TEXT NOT NULL,
                    rata_suhu_harian REAL NOT NULL,
                    rata_kelembapan_harian REAL NOT NULL,
                    total_gangguan_hama INTEGER DEFAULT 0,
                    catatan_kondisi TEXT
                )
            """)
            print("[DB] Menggunakan SQLite lokal (agroguard_local.db).")
        conn.commit()
    finally:
        cursor.close()
        conn.close()


def simpan_log_dan_harian(data):
    conn, db_type = get_db_connection()
    cursor = conn.cursor()
    tanggal = datetime.now().strftime("%Y-%m-%d")

    try:
        tabel_log = "kebunku.log_sensor_mitigasi" if db_type == "postgres" else "log_sensor_mitigasi"
        placeholder = "%s" if db_type == "postgres" else "?"
        nilai_log = (
            data["waktu"],
            data["suhu"],
            data["kelembapan"],
            data["tren_naik"],
            bool(data["waktu_malam"]),
            bool(data["status_hama"].startswith("BAHAYA_HAMA")),
            "ON" if data["uv_on"] else "OFF",
            "ON" if data["getar_on"] else "OFF",
            "ON" if data["kipas_on"] else "OFF",
            data["sudut_servo"],
        )
        cursor.execute(f"""
            INSERT INTO {tabel_log}
            (waktu, suhu, kelembapan, tren_naik, waktu_malam, terdeteksi_hama,
             status_uv, status_getaran, status_kipas, sudut_servo)
            VALUES ({", ".join([placeholder] * len(nilai_log))})
        """, nilai_log)

        if db_type == "postgres":
            cursor.execute("""
                INSERT INTO kebunku.progres_pertumbuhan_harian
                (hari_ke, tanggal, fase_pertumbuhan, rata_suhu_harian,
                 rata_kelembapan_harian, total_gangguan_hama, catatan_kondisi)
                VALUES (%s, %s, %s, %s, %s, %s, %s)
                ON CONFLICT (hari_ke) DO UPDATE SET
                    tanggal = EXCLUDED.tanggal,
                    fase_pertumbuhan = EXCLUDED.fase_pertumbuhan,
                    rata_suhu_harian = EXCLUDED.rata_suhu_harian,
                    rata_kelembapan_harian = EXCLUDED.rata_kelembapan_harian,
                    total_gangguan_hama = EXCLUDED.total_gangguan_hama,
                    catatan_kondisi = EXCLUDED.catatan_kondisi
            """, (
                data["hari_ke"], tanggal, data["fase_pertumbuhan"],
                data["suhu"], data["kelembapan"],
                data["total_gangguan_harian"], data["catatan_kondisi"],
            ))
        else:
            cursor.execute("""
                INSERT OR REPLACE INTO progres_pertumbuhan_harian
                (hari_ke, tanggal, fase_pertumbuhan, rata_suhu_harian,
                 rata_kelembapan_harian, total_gangguan_hama, catatan_kondisi)
                VALUES (?, ?, ?, ?, ?, ?, ?)
            """, (
                data["hari_ke"], tanggal, data["fase_pertumbuhan"],
                data["suhu"], data["kelembapan"],
                data["total_gangguan_harian"], data["catatan_kondisi"],
            ))
        conn.commit()
    finally:
        cursor.close()
        conn.close()


# ==========================================================
# LOGIKA INTI (MOVING TREND, MIKROKLIMAT, HAMA MALAM)
# ==========================================================
def cek_waktu_malam(simulasi_malam: bool) -> bool:
    if simulasi_malam:
        return True
    jam = datetime.now().hour
    return jam >= 18 or jam < 6


def hitung_tren_kelembapan(riwayat_rh: list, rh_baru: float, maks_sampel=5) -> float:
    riwayat_rh.append(rh_baru)
    if len(riwayat_rh) > maks_sampel:
        riwayat_rh.pop(0)
    if len(riwayat_rh) < 2:
        return 0.0
    return round(riwayat_rh[-1] - riwayat_rh[0], 2)


def evaluasi_mikroklimat(suhu: float, kelembapan: float, tren: float, batas_rh: float):
    if kelembapan > batas_rh or suhu > BATAS_SUHU_MAX:
        return "MITIGASI_AKTIF", True, 90
    elif tren >= KENAIKAN_TREN_PREVENTIF:
        return "MITIGASI_PREVENTIF", False, 45
    return "UDARA_NORMAL", False, 0


def evaluasi_hama(pir: bool, jarak: float, terkunci: bool, malam: bool):
    ada_hama = pir or (jarak < BATAS_JARAK_CELAH)
    if terkunci and ada_hama:
        if malam:
            return "BAHAYA_HAMA_MALAM", True, True, True   # UV + Getar + Buzzer
        return "BAHAYA_HAMA_SIANG", False, True, True      # Getar + Buzzer
    elif not terkunci and ada_hama:
        return "AKTIVITAS_PETUGAS", False, False, False
    return "AMAN", False, False, False


# ==========================================================
# THREAD 1: AKUISISI SENSOR & MITIGASI REAL-TIME
# ==========================================================
def thread_sensor_dan_mitigasi():
    riwayat_rh = []
    while not stop_event.is_set():
        suhu, kelembapan = hw.baca_dht22()
        gerakan_pir = hw.baca_pir()
        jarak_celah = hw.baca_ultrasonik()

        with state_lock:
            batas_rh = state["batas_kelembapan"]
            terkunci = state["mode_terkunci"]
            sim_malam = state["simulasi_malam"]
            manual = state["manual_override"]
            m_kipas = state["manual_kipas"]
            m_servo = state["manual_servo"]
            m_uv = state["manual_uv"]
            m_getar = state["manual_getar"]
            m_buzzer = state["manual_buzzer"]

        malam = cek_waktu_malam(sim_malam)
        tren = hitung_tren_kelembapan(riwayat_rh, kelembapan)

        if manual:
            status_udara = "MANUAL_OVERRIDE"
            status_hama = "MANUAL_OVERRIDE"
            kipas_on, sudut_servo = m_kipas, m_servo
            uv_on, getar_on, buzzer_on = m_uv, m_getar, m_buzzer
        else:
            status_udara, kipas_on, sudut_servo = evaluasi_mikroklimat(
                suhu, kelembapan, tren, batas_rh
            )
            status_hama, uv_on, getar_on, buzzer_on = evaluasi_hama(
                gerakan_pir, jarak_celah, terkunci, malam
            )

        hw.set_kipas(kipas_on)
        hw.set_servo(sudut_servo)
        hw.set_pengusir_hama(uv_on, getar_on, buzzer_on)
        bahaya = status_udara == "MITIGASI_AKTIF" or status_hama.startswith("BAHAYA_HAMA")
        hw.set_led_indikator(bahaya)

        waktu_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

        with state_lock:
            if status_hama.startswith("BAHAYA_HAMA"):
                state["total_gangguan_harian"] += 1
                hama_trigger_event.set()

            state.update({
                "waktu": waktu_str,
                "suhu": suhu,
                "kelembapan": kelembapan,
                "tren_naik": tren,
                "jarak_celah": jarak_celah,
                "gerakan_pir": gerakan_pir,
                "waktu_malam": malam,
                "status_udara": status_udara,
                "status_hama": status_hama,
                "kipas_on": kipas_on,
                "sudut_servo": sudut_servo,
                "uv_on": uv_on,
                "getar_on": getar_on,
                "buzzer_on": buzzer_on,
            })
            snapshot = dict(state)

        simpan_log_dan_harian(snapshot)
        print(
            f"[T1 {waktu_str}] T:{suhu}°C RH:{kelembapan}% (Tren:{tren:+.1f}%) "
            f"| {status_udara} (Kipas:{kipas_on}, Servo:{sudut_servo}°) "
            f"| {status_hama} (UV:{uv_on}, Getar:{getar_on}, Buzzer:{buzzer_on})"
        )
        time.sleep(2)


# ==========================================================
# THREAD 2: KAMERA SIMPEL (fswebcam di RPi, Simulasi di Windows)
# ==========================================================
def thread_kamera_simpel():
    while not stop_event.is_set():
        if not hama_trigger_event.wait(timeout=1.0):
            continue
        hama_trigger_event.clear()

        waktu_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        if shutil.which("fswebcam"):
            try:
                subprocess.run(
                    ["fswebcam", "-r", "640x480", "--no-banner", FOTO_BUKTI_PATH],
                    check=True,
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                    timeout=10,
                )
                print(f"[T2 Kamera] Foto bukti tersimpan -> {FOTO_BUKTI_PATH}")
            except Exception as e:
                print(f"[T2 Kamera] Gagal mengambil foto: {e}")
        else:
            print(f"[T2 Kamera Simulasi | {waktu_str}] Hama terdeteksi -> siap jepret via fswebcam di RPi.")

        time.sleep(3)


# ==========================================================
# THREAD 3: FLASK WEB SERVER & REST API
# ==========================================================
app = Flask(__name__, template_folder=TEMPLATE_DIR, static_folder=STATIC_DIR)
CORS(app)


@app.route("/")
def index():
    if os.path.exists(os.path.join(TEMPLATE_DIR, "index.html")):
        return render_template("index.html")
    return jsonify({
        "status": "Backend AgroGuard Pi aktif",
        "info": "Letakkan frontend/templates/index.html untuk menampilkan Web Dashboard.",
        "endpoints": ["/api/status", "/api/kontrol", "/api/harian"],
    })


@app.route("/api/status")
def api_status():
    with state_lock:
        return jsonify(state)


@app.route("/api/kontrol", methods=["POST"])
def api_kontrol():
    body = request.get_json(force=True)
    with state_lock:
        for kunci in [
            "batas_kelembapan", "mode_terkunci", "simulasi_malam",
            "manual_override", "manual_kipas", "manual_servo",
            "manual_uv", "manual_getar", "manual_buzzer",
        ]:
            if kunci in body:
                state[kunci] = body[kunci]
        return jsonify({"ok": True, "state": state})


@app.route("/api/harian", methods=["GET", "POST"])
def api_harian():
    if request.method == "POST":
        body = request.get_json(force=True)
        with state_lock:
            state["hari_ke"] = int(body.get("hari_ke", state["hari_ke"]))
            state["fase_pertumbuhan"] = body.get("fase_pertumbuhan", state["fase_pertumbuhan"])
            state["catatan_kondisi"] = body.get("catatan_kondisi", state["catatan_kondisi"])
            snapshot = dict(state)
        simpan_log_dan_harian(snapshot)
        return jsonify({"ok": True})

    conn, db_type = get_db_connection()
    cursor = conn.cursor()
    tabel = "kebunku.progres_pertumbuhan_harian" if db_type == "postgres" else "progres_pertumbuhan_harian"
    try:
        cursor.execute(f"""
            SELECT hari_ke, tanggal, fase_pertumbuhan, rata_suhu_harian,
                   rata_kelembapan_harian, total_gangguan_hama, catatan_kondisi
            FROM {tabel}
            ORDER BY hari_ke ASC
        """)
        rows = cursor.fetchall()
        hasil = [
            {
                "hari_ke": r[0], "tanggal": str(r[1]), "fase_pertumbuhan": r[2],
                "rata_suhu_harian": r[3], "rata_kelembapan_harian": r[4],
                "total_gangguan_hama": r[5], "catatan_kondisi": r[6],
            }
            for r in rows
        ]
        return jsonify(hasil)
    finally:
        cursor.close()
        conn.close()


if __name__ == "__main__":
    print(f"=== Lihat Kebunku / AgroGuard Pi Aktif (Simulasi HW: {hw.simulation}) ===")
    inisialisasi_database()

    t1 = threading.Thread(target=thread_sensor_dan_mitigasi, daemon=True)
    t2 = threading.Thread(target=thread_kamera_simpel, daemon=True)
    t1.start()
    t2.start()

    try:
        app.run(host="0.0.0.0", port=5000, debug=False, use_reloader=False)
    except KeyboardInterrupt:
        print("\nMenghentikan sistem...")
    finally:
        stop_event.set()
        hw.cleanup()
        print("GPIO dibersihkan. Sistem berhenti aman.")