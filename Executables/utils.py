import os
import sys
from hashlib import pbkdf2_hmac
from Crypto.Cipher import AES
from Crypto.Random import get_random_bytes
import base64
import hashlib
import json
import requests  # <-- MENGGANTIKAN PARAMIKO
import threading
from stegano import lsb
from cryptography.hazmat.primitives.kdf.scrypt import Scrypt
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.backends import default_backend

# --- FUNGSI HELPER PATH (.EXE) ---
# (Ini tidak berubah, masih penting)
def get_base_path():
    if getattr(sys, 'frozen', False):
        return os.path.dirname(sys.executable)
    else:
        return os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

def get_resource_path(relative_path):
    try:
        base_path = sys._MEIPASS
    except Exception:
        base_path = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(base_path, relative_path)

# --- FUNGSI HASH PASSWORD ---
# (Tidak berubah, enkripsi tetap di lokal)
def hash_password(password):
    salt = os.urandom(16)
    hashed_password = hashlib.pbkdf2_hmac('sha256', password.encode('utf-8'), salt, 100000)
    return salt.hex(), hashed_password.hex()

def verify_password(stored_salt_hex, stored_hash_hex, password_to_check):
    try:
        stored_salt = bytes.fromhex(stored_salt_hex)
        stored_hash = bytes.fromhex(stored_hash_hex)
        check_hash = hashlib.pbkdf2_hmac('sha256', password_to_check.encode('utf-8'), stored_salt, 100000)
        return check_hash == stored_hash
    except (ValueError, TypeError):
        return False

# --- [ LOGIKA BARU: API KLIEN ] ---
# --- [ UBAH DI SINI ] ---
API_BASE_URL = "https://morszeroth.fyuko.dev" # <-- Alamat HTTPS Anda
# --- [ SELESAI UBAHAN ] ---

# --- MANAJEMEN USER (DIUBAH TOTAL) ---
class UserManager:
    def __init__(self):
        self.api_url = API_BASE_URL
        print("UserManager (API Mode) diinisialisasi.")

    def register_user(self, username, password):
        # 1. Enkripsi/hash password di LOKAL
        salt_hex, hash_hex = hash_password(password)
        
        # 2. Kirim data ke API
        payload = {
            "username": username,
            "salt_hex": salt_hex,
            "hash_hex": hash_hex
        }
        try:
            response = requests.post(f"{self.api_url}/register", json=payload, timeout=5)
            
            if response.status_code == 200:
                return True, response.json().get("message", "Akun berhasil dibuat!")
            else:
                # Ambil pesan error dari server
                return False, response.json().get("message", "Username sudah ada.")
        
        except requests.exceptions.ConnectionError:
            return False, "Koneksi ke server gagal. Cek internet Anda."
        except Exception as e:
            return False, f"Error: {e}"

    def verify_user(self, username, password):
        # 1. Minta salt dan hash dari server
        try:
            response = requests.post(f"{self.api_url}/login", json={"username": username}, timeout=5)
            
            if response.status_code != 200:
                return False # Server error

            data = response.json()
            stored_salt_hex = data['salt_hex']
            stored_hash_hex = data['hash_hex']

            # 2. Verifikasi password di LOKAL (server tidak pernah lihat password Anda)
            return verify_password(stored_salt_hex, stored_hash_hex, password)

        except requests.exceptions.ConnectionError:
            print("Verifikasi gagal: Tidak bisa terhubung ke server.")
            return False
        except Exception as e:
            print(f"Error verifikasi: {e}")
            return False

# --- MANAJEMEN PESAN (DIUBAH TOTAL) ---
class MessageManager:
    def __init__(self):
        self.api_url = API_BASE_URL
        print("MessageManager (API Mode) diinisialisasi.")
        # Kita tidak perlu lagi path folder chat lokal

    def get_chat_id(self, user1, user2):
        users = sorted([user1, user2])
        return f"{users[0]}_{users[1]}"

    def load_messages(self, chat_id):
        # Membaca riwayat chat DARI VPS
        try:
            response = requests.get(f"{self.api_url}/load_messages/{chat_id}", timeout=5)
            if response.status_code == 200:
                return response.json() # Ini akan mengembalikan list [ ]
            else:
                return []
        except:
            print("Gagal memuat pesan dari server.")
            return [] # Kembalikan list kosong jika gagal

    def save_message(self, chat_id, message_data):
        # Menambahkan 'chat_id' ke metadata untuk API
        message_data['chat_id'] = chat_id
        
        # Mengirim pesan KE VPS
        try:
            # Tidak perlu thread, 'requests' cukup cepat
            response = requests.post(f"{self.api_url}/save_message", json=message_data, timeout=5)
            if response.status_code == 200:
                print("Pesan berhasil disimpan ke server.")
            else:
                print("Gagal menyimpan pesan ke server.")
        except Exception as e:
            print(f"Error menyimpan pesan: {e}")

# --- FUNGSI SUPER ENKRIPSI (Klasik) ---
# (Tidak berubah)
def vigenere_encrypt(plain_text, key):
    encrypted_text = ""
    key_index = 0
    key = key.lower()
    if not key: key = "defaultkey"
    for char in plain_text:
        if 'a' <= char <= 'z':
            key_char = key[key_index % len(key)]; key_offset = ord(key_char) - ord('a')
            new_char_code = (ord(char) - ord('a') + key_offset) % 26
            encrypted_text += chr(new_char_code + ord('a')); key_index += 1
        elif 'A' <= char <= 'Z':
            key_char = key[key_index % len(key)]; key_offset = ord(key_char) - ord('a')
            new_char_code = (ord(char) - ord('A') + key_offset) % 26
            encrypted_text += chr(new_char_code + ord('A')); key_index += 1
        else: encrypted_text += char
    return encrypted_text

def vigenere_decrypt(encrypted_text, key):
    decrypted_text = ""
    key_index = 0
    key = key.lower()
    if not key: key = "defaultkey"
    for char in encrypted_text:
        if 'a' <= char <= 'z':
            key_char = key[key_index % len(key)]; key_offset = ord(key_char) - ord('a')
            new_char_code = (ord(char) - ord('a') - key_offset) % 26
            decrypted_text += chr(new_char_code + ord('a')); key_index += 1
        elif 'A' <= char <= 'Z':
            key_char = key[key_index % len(key)]; key_offset = ord(key_char) - ord('a')
            new_char_code = (ord(char) - ord('A') - key_offset) % 26
            decrypted_text += chr(new_char_code + ord('A')); key_index += 1
        else: decrypted_text += char
    return decrypted_text

# --- CRYPTO ENGINE (Modern) ---
# (Tidak berubah)
class CryptoEngine:
    def __init__(self, password: str):
        self.password = password.encode('utf-8')
    def _derive_key(self, salt: bytes) -> bytes:
        kdf = Scrypt(salt=salt, length=32, n=2**14, r=8, p=1, backend=default_backend())
        return kdf.derive(self.password)
    def encrypt(self, data: bytes) -> bytes:
        salt = os.urandom(16); key = self._derive_key(salt)
        aesgcm = AESGCM(key); nonce = os.urandom(12)
        encrypted_data = aesgcm.encrypt(nonce, data, None)
        return base64.b64encode(salt + nonce + encrypted_data) 
    def decrypt(self, combined_payload_b64: bytes) -> bytes:
        try:
            combined_payload = base64.b64decode(combined_payload_b64)
            salt = combined_payload[:16]; nonce = combined_payload[16:28]
            encrypted_data = combined_payload[28:]
            key = self._derive_key(salt)
            aesgcm = AESGCM(key)
            return aesgcm.decrypt(nonce, encrypted_data, None)
        except Exception as e:
            raise ValueError("Gagal mendekripsi data: Password salah atau data korup.")

# --- KONFIGURASI KUNCI USB ---
# (Tidak berubah, ini 100% LOKAL)
HARDCODED_SECRET = "ini-adalah-kunci-rahasia-saya-yang-sangat-panjang-12345"
SALT_SIZE = 16
KEY_SIZE = 32
ITERATIONS = 100000
HASH_ALG = "sha256" # <-- Saya perbaiki typo 'sha250' Anda

def encrypt_config(plain_text_key, password):
    salt = get_random_bytes(SALT_SIZE)
    key = pbkdf2_hmac(HASH_ALG, password.encode("utf-8"), salt, ITERATIONS, KEY_SIZE)
    cipher = AES.new(key, AES.MODE_GCM)
    ciphertext, tag = cipher.encrypt_and_digest(plain_text_key.encode("utf-8"))
    encrypted_data = {
        "salt": salt.hex(), "nonce": cipher.nonce.hex(),
        "tag": tag.hex(), "ciphertext": ciphertext.hex(),
    }
    return json.dumps(encrypted_data).encode("utf-8")

def decrypt_config(encrypted_data_bytes, password):
    try:
        encrypted_data = json.loads(encrypted_data_bytes.decode("utf-8"))
        salt = bytes.fromhex(encrypted_data["salt"])
        nonce = bytes.fromhex(encrypted_data["nonce"])
        tag = bytes.fromhex(encrypted_data["tag"])
        ciphertext = bytes.fromhex(encrypted_data["ciphertext"])
        key = pbkdf2_hmac(HASH_ALG, password.encode("utf-8"), salt, ITERATIONS, KEY_SIZE)
        cipher = AES.new(key, AES.MODE_GCM, nonce=nonce)
        plain_text_bytes = cipher.decrypt_and_verify(ciphertext, tag)
        return plain_text_bytes.decode("utf-8")
    except Exception as e:
        return None