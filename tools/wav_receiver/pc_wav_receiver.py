"""
ASTHMA_AIOT - Server nhan PCM tu ESP32-S3 va dong goi thanh file .wav chuan
(BAN DA SUA)

Van de cua ban cu:
  - Chi xu ly 1 ket noi tai 1 thoi diem, KHONG co timeout. Neu ESP32 ket noi
    roi treo giua chung (mat goi, het buffer TCP...), script dung yen VINH VIEN
    o dong recv() -> khong bao loi, khong luu file, khong nhan them ket noi nao
    nua. Dung dung hien tuong ban gap: "Ket noi tu (...)" roi im lang.
  - Khong bao gio tra loi cho ESP32, nen ESP32 khong biet file co ve hay khong
    va van in "Da gui ... .wav".

Ban nay:
  - Moi ket noi chay trong 1 thread rieng -> 1 ket noi hong khong lam chet server.
  - Co timeout 10 giay cho moi thao tac doc.
  - In tien do nhan du lieu.
  - Nhan thieu van luu file (them hau to _partial) de con nghe kiem tra.
  - Gui lai "OK\\n" (hoac "ERR ...\\n") de firmware biet ket qua that su.
  - Khong ghi de file cu: tu tang so neu file da ton tai.

Cach dung:
    python3 pc_wav_receiver.py
"""

import os
import re
import socket
import threading
import wave

HOST = "0.0.0.0"
PORT = 5005
DATASET_DIR = "dataset"

SAMPLE_RATE = 16000
CHANNELS = 1
SAMPWIDTH = 2  # 16-bit

SOCKET_TIMEOUT = 10.0  # giay
LABEL_RE = re.compile(r"^[a-z0-9_]{1,32}$")  # nhan tu do, vd: room_breath_1


def unique_path(folder: str, label: str, index: int, suffix: str = "") -> str:
    """Tra ve duong dan chua ton tai, tu tang index neu bi trung."""
    i = index
    while True:
        path = os.path.join(folder, f"{label}_{i:03d}{suffix}.wav")
        if not os.path.exists(path):
            return path
        i += 1


def save_wav(label: str, index: int, pcm_data: bytes, partial: bool) -> str:
    folder = os.path.join(DATASET_DIR, label)
    os.makedirs(folder, exist_ok=True)
    filename = unique_path(folder, label, index, "_partial" if partial else "")

    with wave.open(filename, "wb") as wf:
        wf.setnchannels(CHANNELS)
        wf.setsampwidth(SAMPWIDTH)
        wf.setframerate(SAMPLE_RATE)
        wf.writeframes(pcm_data)

    return filename


def recv_header_line(conn: socket.socket, limit: int = 128) -> bytes:
    line = b""
    while not line.endswith(b"\n") and len(line) < limit:
        b = conn.recv(1)
        if not b:
            break
        line += b
    return line


def recv_body(conn: socket.socket, nbytes: int, addr) -> bytes:
    """Nhan nbytes byte, in tien do, dung lai khi peer dong hoac timeout."""
    chunks = []
    got = 0
    next_report = nbytes // 4 if nbytes >= 4 else nbytes
    while got < nbytes:
        chunk = conn.recv(min(65536, nbytes - got))
        if not chunk:
            print(f"  [{addr[0]}] Peer dong ket noi som tai {got}/{nbytes} byte")
            break
        chunks.append(chunk)
        got += len(chunk)
        if next_report and got >= next_report:
            print(f"  [{addr[0]}] ... {got}/{nbytes} byte ({got * 100 // nbytes}%)")
            next_report += nbytes // 4
    return b"".join(chunks)


def handle_conn(conn: socket.socket, addr) -> None:
    conn.settimeout(SOCKET_TIMEOUT)
    try:
        header_line = recv_header_line(conn)
        if not header_line:
            print(f"[{addr[0]}] Ket noi dong ma khong gui gi (co the la lenh 'ping').")
            return

        raw = header_line.decode(errors="replace").strip()
        print(f"[{addr[0]}] Header: {raw!r}")

        parts = raw.split("|")
        if len(parts) != 3:
            conn.sendall(b"ERR bad header\n")
            print(f"[{addr[0]}] [LOI] Header sai dinh dang, mong doi label|index|nbytes")
            return

        label, index_str, nbytes_str = parts
        if not LABEL_RE.match(label):
            conn.sendall(b"ERR bad label\n")
            print(f"[{addr[0]}] [LOI] Nhan khong hop le: {label}")
            return

        index = int(index_str)
        nbytes = int(nbytes_str)
        if nbytes <= 0 or nbytes > 40_000_000:  # 40 MB ~ 20 phut @16kHz/16bit
            conn.sendall(b"ERR bad size\n")
            print(f"[{addr[0]}] [LOI] Kich thuoc bat thuong: {nbytes}")
            return

        pcm_data = recv_body(conn, nbytes, addr)
        partial = len(pcm_data) != nbytes
        if partial:
            print(f"[{addr[0]}] [CANH BAO] Nhan thieu: {len(pcm_data)}/{nbytes} byte")

        if not pcm_data:
            conn.sendall(b"ERR no data\n")
            return

        filename = save_wav(label, index, pcm_data, partial)
        secs = len(pcm_data) / (SAMPLE_RATE * SAMPWIDTH)
        print(f"[{addr[0]}] Da luu: {filename} ({len(pcm_data)} byte, {secs:.2f}s)")

        try:
            conn.sendall(b"OK\n" if not partial else b"ERR partial\n")
        except OSError:
            pass

    except socket.timeout:
        print(f"[{addr[0]}] [LOI] TIMEOUT sau {SOCKET_TIMEOUT}s - ESP32 ngung gui giua chung.")
    except Exception as e:
        print(f"[{addr[0]}] [LOI] Xu ly ket noi that bai: {e}")
    finally:
        try:
            conn.shutdown(socket.SHUT_RDWR)
        except OSError:
            pass
        conn.close()


def main():
    srv = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    srv.bind((HOST, PORT))
    srv.listen(5)
    print(f"Dang lang nghe tren cong {PORT} ... (Ctrl+C de dung)")
    print(f"Thu muc luu: {os.path.abspath(DATASET_DIR)}")

    try:
        while True:
            conn, addr = srv.accept()
            print(f"Ket noi tu {addr}")
            t = threading.Thread(target=handle_conn, args=(conn, addr), daemon=True)
            t.start()
    except KeyboardInterrupt:
        print("\nDung server.")
    finally:
        srv.close()


if __name__ == "__main__":
    main()