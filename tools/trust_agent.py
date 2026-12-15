#!/usr/bin/env python3
"""
Grevikt Trust Agent — runs in background on YOUR PC.
Auto-detects new serial devices (BadUSB plug-in) and sends the trust token
so the payload skips execution on your machine.

Usage:
    pip install pyserial
    python trust_agent.py

Set TRUST_TOKEN below or pass as argument:
    python trust_agent.py MYSAFEPC
"""

import sys
import time
import threading

import serial
import serial.tools.list_ports

TRUST_TOKEN = "YOURTOKEN"
BAUD = 115200
SCAN_INTERVAL = 0.5
SEND_TIMEOUT = 2.0

known_ports = set()
lock = threading.Lock()


def get_current_ports():
    return {p.device for p in serial.tools.list_ports.comports()}


def send_token(port):
    try:
        s = serial.Serial()
        s.port = port
        s.baudrate = BAUD
        s.timeout = SEND_TIMEOUT
        s.dsrdtr = False
        s.dtr = False
        s.open()
        time.sleep(0.3)
        s.write((TRUST_TOKEN + "\n").encode())
        s.flush()
        time.sleep(0.1)
        print(f"[+] Sent trust token to {port}")
        try:
            s.close()
        except Exception:
            pass
    except Exception as e:
        print(f"[-] Failed on {port}: {e}")


def monitor():
    global known_ports
    known_ports = get_current_ports()
    print(f"[*] Trust Agent running — token: {TRUST_TOKEN}")
    print(f"[*] Monitoring for new serial devices (known: {len(known_ports)})")

    while True:
        time.sleep(SCAN_INTERVAL)
        current = get_current_ports()
        new_ports = current - known_ports

        for port in new_ports:
            print(f"[!] New device detected: {port}")
            threading.Thread(target=send_token, args=(port,), daemon=True).start()

        with lock:
            known_ports = current


if __name__ == "__main__":
    if len(sys.argv) > 1:
        TRUST_TOKEN = sys.argv[1]
    monitor()
