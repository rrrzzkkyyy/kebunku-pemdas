"""
Modul Kendali Hardware (Sensor & Aktuator) — Lihat Kebunku / AgroGuard Pi
Pemetaan Pin: Mode BCM sesuai Blueprint 2 (100% Dry Setup)
"""

import time
import random

# Deteksi otomatis: Raspberry Pi asli vs Laptop (Mode Simulasi)
try:
    import RPi.GPIO as GPIO
    RASPBERRY_PI = True
except ImportError:
    RASPBERRY_PI = False

try:
    import board
    import adafruit_dht
    DHT_LIB_AVAILABLE = True
except ImportError:
    DHT_LIB_AVAILABLE = False


# ==============================================================================
# KONFIGURASI PIN GPIO (MODE BCM — SESUAI BLUEPRINT 2)
# ==============================================================================
# Input Sensor
PIN_DHT = 4               # Pin fisik 7  | DHT22 (3.3V, pull-up 10kΩ ke 3.3V)
PIN_PIR = 17              # Pin fisik 11 | PIR HC-SR501 (VCC 5V, OUT 3.3V)
PIN_TRIG = 23             # Pin fisik 16 | HC-SR04 TRIG (Output pulsa 10µs)
PIN_ECHO = 24             # Pin fisik 18 | HC-SR04 ECHO (WAJIB Voltage Divider 1kΩ & 2kΩ)

# Output Aktuator Mitigasi Udara
PIN_RELAY_KIPAS = 27      # Pin fisik 13 | Relay 1-ch Kipas Exhaust 5V
PIN_SERVO_VENTILASI = 18  # Pin fisik 12 | Servo SG90 (PWM 50 Hz)

# Output Aktuator Pengusir Hama
PIN_LED_UV = 19           # Pin fisik 35 | LED UV-A 395 nm (via transistor NPN + R 1kΩ)
PIN_VIBRATION = 26        # Pin fisik 37 | Vibration Motor (via transistor NPN + dioda 1N4001)
PIN_BUZZER = 22           # Pin fisik 15 | Buzzer Aktif (modul 3.3V / transistor)

# Output LED Indikator Breadboard (Opsional — Usulan Blueprint 2)
PIN_LED_MERAH = 5         # Pin fisik 29 | LED Indikator Bahaya (via R 220Ω)
PIN_LED_HIJAU = 6         # Pin fisik 31 | LED Indikator Aman (via R 220Ω)

# Modul relay 1-channel umumnya Active-LOW (LOW = menyala, HIGH = mati).
# Ubah ke False jika relay milikmu menyala saat diberi sinyal HIGH.
RELAY_ACTIVE_LOW = True


class HardwareController:
    def __init__(self, force_simulation: bool = False):
        self.simulation = force_simulation or (not RASPBERRY_PI)
        self.sudut_servo_terakhir = -1
        self.suhu_terakhir = 27.5
        self.kelembapan_terakhir = 65.0
        self.dht_device = None
        self.pwm_servo = None

        if not self.simulation:
            GPIO.setmode(GPIO.BCM)
            GPIO.setwarnings(False)

            # Setup Pin Input
            GPIO.setup(PIN_PIR, GPIO.IN)
            GPIO.setup(PIN_ECHO, GPIO.IN)

            # Setup Pin Output
            GPIO.setup(PIN_TRIG, GPIO.OUT, initial=GPIO.LOW)
            GPIO.setup(PIN_SERVO_VENTILASI, GPIO.OUT)
            GPIO.setup(PIN_LED_UV, GPIO.OUT, initial=GPIO.LOW)
            GPIO.setup(PIN_VIBRATION, GPIO.OUT, initial=GPIO.LOW)
            GPIO.setup(PIN_BUZZER, GPIO.OUT, initial=GPIO.LOW)
            GPIO.setup(PIN_LED_MERAH, GPIO.OUT, initial=GPIO.LOW)
            GPIO.setup(PIN_LED_HIJAU, GPIO.OUT, initial=GPIO.HIGH)

            relay_off = GPIO.HIGH if RELAY_ACTIVE_LOW else GPIO.LOW
            GPIO.setup(PIN_RELAY_KIPAS, GPIO.OUT, initial=relay_off)

            # Inisialisasi PWM 50 Hz untuk Servo SG90 (posisi awal tertutup 0°)
            self.pwm_servo = GPIO.PWM(PIN_SERVO_VENTILASI, 50)
            self.pwm_servo.start(0)
            self.set_servo(0)

            # Inisialisasi Sensor DHT22 pada GPIO 4 (board.D4)
            if DHT_LIB_AVAILABLE:
                self.dht_device = adafruit_dht.DHT22(board.D4, use_pulseio=False)
            else:
                print("[PERINGATAN] Library 'adafruit-circuitpython-dht' belum terpasang.")

    # ==========================================================================
    # PEMBACAAN SENSOR
    # ==========================================================================
    def baca_dht22(self) -> tuple[float, float]:
        """Membaca suhu (°C) dan kelembapan (% RH) dari DHT22."""
        if self.simulation or self.dht_device is None:
            self.suhu_terakhir = round(random.uniform(25.5, 33.5), 1)
            self.kelembapan_terakhir = round(random.uniform(62.0, 76.0), 1)
            return self.suhu_terakhir, self.kelembapan_terakhir

        try:
            suhu = self.dht_device.temperature
            kelembapan = self.dht_device.humidity
            if suhu is not None and kelembapan is not None:
                self.suhu_terakhir = round(float(suhu), 1)
                self.kelembapan_terakhir = round(float(kelembapan), 1)
        except RuntimeError:
            # Error checksum sesaat wajar pada DHT22; gunakan pembacaan valid terakhir
            pass
        except Exception as err:
            print(f"[DHT22 Error] {err}")

        return self.suhu_terakhir, self.kelembapan_terakhir

    def baca_pir(self) -> bool:
        """Mengembalikan True jika PIR HC-SR501 mendeteksi gerakan panas tubuh."""
        if self.simulation:
            return random.choice([False, False, False, False, True])
        return bool(GPIO.input(PIN_PIR))

    def _ukur_jarak_sekali(self) -> float:
        """Mengambil satu sampel jarak (cm) dari sensor ultrasonik HC-SR04."""
        GPIO.output(PIN_TRIG, GPIO.LOW)
        time.sleep(0.00002)
        GPIO.output(PIN_TRIG, GPIO.HIGH)
        time.sleep(0.00001)  # Pulsa pemicu 10 mikrodetik
        GPIO.output(PIN_TRIG, GPIO.LOW)

        batas_waktu = time.time() + 0.04  # Timeout 40 ms agar tidak hang
        mulai = time.time()
        while GPIO.input(PIN_ECHO) == 0:
            mulai = time.time()
            if mulai > batas_waktu:
                return 99.9

        selesai = time.time()
        while GPIO.input(PIN_ECHO) == 1:
            selesai = time.time()
            if selesai > batas_waktu:
                return 99.9

        durasi = selesai - mulai
        jarak_cm = (durasi * 34300) / 2
        if jarak_cm < 2.0 or jarak_cm > 400.0:
            return 99.9
        return round(jarak_cm, 1)

    def baca_ultrasonik(self, sampel: int = 3) -> float:
        """Mengembalikan median dari beberapa sampel HC-SR04 agar data stabil."""
        if self.simulation:
            return round(random.uniform(12.0, 30.0), 1)

        hasil = []
        for _ in range(max(1, sampel)):
            hasil.append(self._ukur_jarak_sekali())
            time.sleep(0.02)

        hasil.sort()
        return hasil[len(hasil) // 2]

    def baca_semua_sensor(self) -> dict:
        """Membaca seluruh sensor sekaligus dalam satu dictionary."""
        suhu, kelembapan = self.baca_dht22()
        return {
            "suhu": suhu,
            "kelembapan": kelembapan,
            "gerakan_pir": self.baca_pir(),
            "jarak_celah": self.baca_ultrasonik(),
        }

    # ==========================================================================
    # KENDALI AKTUATOR
    # ==========================================================================
    def set_kipas(self, nyala: bool):
        """Menyalakan atau mematikan Kipas Exhaust 5V melalui Relay GPIO 27."""
        if self.simulation:
            return
        if RELAY_ACTIVE_LOW:
            GPIO.output(PIN_RELAY_KIPAS, GPIO.LOW if nyala else GPIO.HIGH)
        else:
            GPIO.output(PIN_RELAY_KIPAS, GPIO.HIGH if nyala else GPIO.LOW)

    def set_servo(self, sudut: int):
        """Menggerakkan Servo SG90 (0° tutup, 45° preventif, 90° buka penuh)."""
        sudut = max(0, min(180, int(sudut)))
        if sudut == self.sudut_servo_terakhir:
            return
        self.sudut_servo_terakhir = sudut

        if self.simulation or self.pwm_servo is None:
            return

        # Rumus standar duty cycle SG90 pada 50 Hz: 0° = 2.5%, 90° = 7.5%, 180° = 12.5%
        duty_cycle = 2.5 + (sudut / 18.0)
        self.pwm_servo.ChangeDutyCycle(duty_cycle)
        time.sleep(0.4)
        self.pwm_servo.ChangeDutyCycle(0)  # Hentikan sinyal agar servo tidak bergetar (jitter)

    def set_uv(self, nyala: bool):
        """Mengontrol LED UV-A 395 nm melalui driver transistor NPN (GPIO 19)."""
        if self.simulation:
            return
        GPIO.output(PIN_LED_UV, GPIO.HIGH if nyala else GPIO.LOW)

    def set_getaran(self, nyala: bool):
        """Mengontrol Vibration Motor alas mika via transistor NPN + dioda (GPIO 26)."""
        if self.simulation:
            return
        GPIO.output(PIN_VIBRATION, GPIO.HIGH if nyala else GPIO.LOW)

    def set_buzzer(self, nyala: bool):
        """Mengontrol Buzzer Aktif pada unit kendali (GPIO 22)."""
        if self.simulation:
            return
        GPIO.output(PIN_BUZZER, GPIO.HIGH if nyala else GPIO.LOW)

    def set_pengusir_hama(self, uv_on: bool, getar_on: bool, buzzer_on: bool):
        """Mengontrol ketiga aktuator pengusir hama secara bersamaan."""
        self.set_uv(uv_on)
        self.set_getaran(getar_on)
        self.set_buzzer(buzzer_on)

    def set_led_indikator(self, bahaya: bool):
        """Menyalakan LED Merah saat bahaya/mitigasi aktif, atau LED Hijau saat aman."""
        if self.simulation:
            return
        GPIO.output(PIN_LED_MERAH, GPIO.HIGH if bahaya else GPIO.LOW)
        GPIO.output(PIN_LED_HIJAU, GPIO.LOW if bahaya else GPIO.HIGH)

    def matikan_semua_aktuator(self):
        """Mengembalikan seluruh aktuator ke kondisi mati/aman."""
        self.set_kipas(False)
        self.set_pengusir_hama(False, False, False)
        self.set_servo(0)
        self.set_led_indikator(False)

    def cleanup(self):
        """Mematikan seluruh aktuator dan melepaskan pin GPIO dengan aman."""
        self.matikan_semua_aktuator()
        if not self.simulation:
            if self.pwm_servo is not None:
                self.pwm_servo.stop()
            if self.dht_device is not None:
                self.dht_device.exit()
            GPIO.cleanup()


# ==============================================================================
# MODE UJI COBA MANDIRI (Jalankan: python backend/hardware.py)
# ==============================================================================
if __name__ == "__main__":
    hw = HardwareController()
    print(f"=== Uji Hardware Lihat Kebunku (Mode Simulasi: {hw.simulation}) ===")
    try:
        print("\n1. Uji Baca Semua Sensor (3x sampel)...")
        for i in range(1, 4):
            data = hw.baca_semua_sensor()
            print(
                f"   [{i}] Suhu: {data['suhu']}°C | RH: {data['kelembapan']}% "
                f"| PIR: {data['gerakan_pir']} | Jarak: {data['jarak_celah']} cm"
            )
            time.sleep(2)

        print("\n2. Uji Servo SG90 (0° -> 45° -> 90° -> 0°)...")
        for sudut in (0, 45, 90, 0):
            print(f"   Servo ke {sudut}°")
            hw.set_servo(sudut)
            time.sleep(1)

        print("\n3. Uji Kipas Exhaust (ON 2 detik -> OFF)...")
        hw.set_kipas(True)
        time.sleep(2)
        hw.set_kipas(False)

        print("\n4. Uji Pengusir Hama Malam: UV-A + Motor Getar + Buzzer (ON 2 detik -> OFF)...")
        hw.set_led_indikator(True)
        hw.set_pengusir_hama(uv_on=True, getar_on=True, buzzer_on=True)
        time.sleep(2)
        hw.set_pengusir_hama(uv_on=False, getar_on=False, buzzer_on=False)
        hw.set_led_indikator(False)

        print("\nSemua pengujian selesai dengan aman.")
    except KeyboardInterrupt:
        print("\nPengujian dihentikan oleh pengguna.")
    finally:
        hw.cleanup()
        print("GPIO dibersihkan.")