#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
GoldDrop Gold Dhamaka - single-session registration bot

One mobile number per session, typed at the prompt.
Random name + random email (letters/digits only: no dot, plus, underscore, space).

    pip install requests rich
    python bot.py

Optional env: SOLVERCF_KEY, PROXY (http://user:pass@host:port)
"""

import base64
import hashlib
import hmac
import json
import os
import random
import re
import string
import sys
import threading
import time
from datetime import datetime, timedelta, timezone

import requests
from rich import box
from rich.align import Align
from rich.console import Console
from rich.panel import Panel
from rich.prompt import Confirm, Prompt
from rich.table import Table
from rich.text import Text

console = Console()
IST = timezone(timedelta(hours=5, minutes=30))

# ─────────────────────────── config ───────────────────────────
SOLVERCF_CLIENT_KEY = os.environ.get("SOLVERCF_KEY", "e472b879-7403-4d66-b2c1-3f46bc4bc26c")
SOLVERCF_CREATE_URL = "https://solvercf.com/token/extension/createTask"
SOLVERCF_RESULT_URL = "https://solvercf.com/token/extension/getTaskResult"

BASE = "https://golddropgolddhamaka.com"
REGISTER_PAGE = BASE + "/register"
SITE_KEY = "0x4AAAAAAGE1rl5Luu7yDEl0"

BATCH_CODE = "KKD2LS01261026"
SOLVE_TIMEOUT = 120
MAX_ATTEMPTS = 3
NET_BACKOFF = (2, 4, 8)

RESULTS_FILE = "results.json"
REJECTED_FILE = "rejected_pincodes.json"

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/157.0.0.0 Safari/537.36")

SIGN_ALPHABET = string.ascii_letters + string.digits

PINCODES = [
    500001, 500002, 500004, 500005, 500013, 500020, 500026, 500028, 500030,
    500036, 500037, 500039, 500041, 500042, 500044, 500057, 500059, 500060,
    500066, 500074, 500080, 500083, 500084, 500093,
    501101, 501111, 501218, 501506, 501509,
    502001, 502102, 502103, 502109, 502110, 502249, 502279, 502310, 502313,
    502345, 502371,
    503001, 503002, 503003, 503111, 503112, 503174, 503185, 503230, 503301,
    504001, 504101, 504103, 504104, 504106, 504203, 504208, 504209, 504296,
    504309,
    505001, 505172, 505184, 505301, 505327, 505455,
    506002, 506003, 506008, 506013, 506134, 506135, 506145, 506303, 506330,
    506342, 506367,
    507001, 507002, 507003, 507134, 507203, 507209, 507304,
    508001, 508105, 508212, 508213, 508224, 508238, 508248, 508253, 508255,
    508278, 508284,
    509001, 509103, 509202, 509209, 509210, 509217,
]

FIRST_NAMES = [
    "Amit", "Rajesh", "Suresh", "Manoj", "Vikram", "Deepak", "Arun", "Sanjay",
    "Ramesh", "Prakash", "Rakesh", "Mukesh", "Kiran", "Anand", "Vinod",
    "Priya", "Sunita", "Kavita", "Rekha", "Neha", "Pooja", "Ritu", "Anjali",
    "Meena", "Geeta", "Savita", "Asha", "Usha", "Seema", "Nisha", "Divya",
    "Sneha", "Shruti", "Aarti", "Swati", "Komal", "Preeti", "Lata", "Mamta",
    "Rahul", "Rohit", "Nitin", "Sachin", "Ajay", "Vijay", "Harish", "Gaurav",
]

LAST_NAMES = [
    "Sharma", "Gupta", "Patel", "Singh", "Kumar", "Verma", "Joshi", "Mishra",
    "Agarwal", "Srivastava", "Yadav", "Chauhan", "Pandey", "Mehta", "Shah",
    "Das", "Roy", "Nair", "Reddy", "Rao", "Iyer", "Pillai", "Menon", "Naidu",
    "Chowdhury", "Bose", "Banerjee", "Kulkarni", "Desai", "Shetty",
]

EMAIL_DOMAINS = ["gmail.com", "gmail.com", "gmail.com", "outlook.com", "yahoo.com"]

# 285-byte 1x1 white JPEG - accepted by the register endpoint
TINY_JPEG = bytes([
    0xFF, 0xD8, 0xFF, 0xE0, 0x00, 0x10, 0x4A, 0x46, 0x49, 0x46, 0x00, 0x01,
    0x01, 0x00, 0x00, 0x01, 0x00, 0x01, 0x00, 0x00, 0xFF, 0xDB, 0x00, 0x43,
    0x00, 0x08, 0x06, 0x06, 0x07, 0x06, 0x05, 0x08, 0x07, 0x07, 0x07, 0x09,
    0x09, 0x08, 0x0A, 0x0C, 0x14, 0x0D, 0x0C, 0x0B, 0x0B, 0x0C, 0x19, 0x12,
    0x13, 0x0F, 0x14, 0x1D, 0x1A, 0x1F, 0x1E, 0x1D, 0x1A, 0x1C, 0x1C, 0x20,
    0x24, 0x2E, 0x27, 0x20, 0x22, 0x2C, 0x23, 0x1C, 0x1C, 0x28, 0x37, 0x29,
    0x2C, 0x30, 0x31, 0x34, 0x34, 0x34, 0x1F, 0x27, 0x39, 0x3D, 0x38, 0x32,
    0x3C, 0x2E, 0x33, 0x34, 0x32, 0xFF, 0xC0, 0x00, 0x0B, 0x08, 0x00, 0x01,
    0x00, 0x01, 0x01, 0x01, 0x11, 0x00, 0xFF, 0xC4, 0x00, 0x1F, 0x00, 0x00,
    0x01, 0x05, 0x01, 0x01, 0x01, 0x01, 0x01, 0x01, 0x00, 0x00, 0x00, 0x00,
    0x00, 0x00, 0x00, 0x00, 0x01, 0x02, 0x03, 0x04, 0x05, 0x06, 0x07, 0x08,
    0x09, 0x0A, 0x0B, 0xFF, 0xC4, 0x00, 0xB5, 0x10, 0x00, 0x02, 0x01, 0x03,
    0x03, 0x02, 0x04, 0x03, 0x05, 0x05, 0x04, 0x04, 0x00, 0x00, 0x01, 0x7D,
    0x01, 0x02, 0x03, 0x00, 0x04, 0x11, 0x05, 0x12, 0x21, 0x31, 0x41, 0x06,
    0x13, 0x51, 0x61, 0x07, 0x22, 0x71, 0x14, 0x32, 0x81, 0x91, 0xA1, 0x08,
    0x23, 0x42, 0xB1, 0xC1, 0x15, 0x52, 0xD1, 0xF0, 0x24, 0x33, 0x62, 0x72,
    0x82, 0x09, 0x0A, 0x16, 0x17, 0x18, 0x19, 0x1A, 0x25, 0x26, 0x27, 0x28,
    0x29, 0x2A, 0x34, 0x35, 0x36, 0x37, 0x38, 0x39, 0x3A, 0x43, 0x44, 0x45,
    0x46, 0x47, 0x48, 0x49, 0x4A, 0x53, 0x54, 0x55, 0x56, 0x57, 0x58, 0x59,
    0x5A, 0x63, 0x64, 0x65, 0x66, 0x67, 0x68, 0x69, 0x6A, 0x73, 0x74, 0x75,
    0x76, 0x77, 0x78, 0x79, 0x7A, 0x83, 0x84, 0x85, 0x86, 0x87, 0x88, 0x89,
    0x8A, 0x92, 0x93, 0x94, 0x95, 0x96, 0x97, 0x98, 0x99, 0x9A, 0xA2, 0xA3,
    0xFF, 0xDA, 0x00, 0x08, 0x01, 0x01, 0x00, 0x00, 0x3F, 0x00, 0x7B, 0x94,
    0x11, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0xFF, 0xD9,
])

# ─────────────────────────── state ───────────────────────────
LOG_LOCK = threading.Lock()
PIN_LOCK = threading.Lock()
PIN_CURSOR = 0
REJECTED = set()

LEVELS = {"info": "grey62", "ok": "green", "warn": "yellow", "err": "red", "win": "bright_cyan"}


# ─────────────────────────── helpers ───────────────────────────
def log(msg, level="info"):
    ts = datetime.now(IST).strftime("%H:%M:%S")
    safe = str(msg).replace("[", r"\[")
    with LOG_LOCK:
        console.print(f"[grey50]{ts}[/grey50] [{LEVELS.get(level, 'white')}]{safe}[/]",
                      highlight=False)


def banner():
    console.clear()
    console.print(Panel(
        Align.center(Text.from_markup(
            "[bold yellow]G O L D D R O P   B O T[/bold yellow]\n"
            "[white]single session - one number[/white]\n"
            "[cyan]random name + random email (letters/digits only)[/cyan]"
        )),
        box=box.DOUBLE, border_style="yellow",
    ))


def show_config():
    table = Table(show_header=False, box=box.ROUNDED, border_style="blue")
    table.add_column("k", style="grey62")
    table.add_column("v", style="bold yellow")
    table.add_row("Endpoint", BASE)
    table.add_row("Batch code", BATCH_CODE)
    table.add_row("Pincode pool", f"{len(PINCODES)} live ({len(REJECTED)} rejected)")
    table.add_row("Email", "random, no dot/plus/underscore/space")
    console.print(table)


def now_iso():
    return datetime.now(IST).isoformat(timespec="seconds")


def random_name():
    return f"{random.choice(FIRST_NAMES)} {random.choice(LAST_NAMES)}"


def random_email(name=None):
    """Local part = letters + digits only. No '.', '+', '_' or space anywhere."""
    if name:
        first, last = name.split(" ", 1)
        local = (first + last).lower()
    else:
        local = (random.choice(FIRST_NAMES) + random.choice(LAST_NAMES)).lower()
    local = re.sub(r"[^a-z0-9]", "", local)
    local += "".join(random.choice(string.digits) for _ in range(random.randint(2, 4)))
    return f"{local}@{random.choice(EMAIL_DOMAINS)}"


# ── pincodes ──
def load_rejected():
    global REJECTED
    try:
        if os.path.exists(REJECTED_FILE):
            with open(REJECTED_FILE, "r", encoding="utf-8") as fh:
                data = json.load(fh)
            if isinstance(data, list):
                REJECTED = {int(str(p)) for p in data if str(p).strip().isdigit()}
    except Exception as exc:
        log(f"rejected pincode load error: {exc}", "err")


def save_rejected():
    try:
        with open(REJECTED_FILE, "w", encoding="utf-8") as fh:
            json.dump(sorted(REJECTED), fh)
    except Exception as exc:
        log(f"rejected pincode save error: {exc}", "err")


def next_pincode():
    global PIN_CURSOR
    with PIN_LOCK:
        pool = [p for p in PINCODES if p not in REJECTED]
        if not pool:
            log("all pincodes rejected, reusing full pool", "warn")
            pool = list(PINCODES)
        pin = pool[PIN_CURSOR % len(pool)]
        PIN_CURSOR += 1
        return str(pin)


def reject_pincode(pin):
    try:
        value = int(str(pin).strip())
    except (TypeError, ValueError):
        return
    with PIN_LOCK:
        if value in REJECTED:
            return
        REJECTED.add(value)
        save_rejected()
    log(f"pincode {value} rejected by server, dropped from pool", "warn")


# ── results ──
def save_result(record):
    try:
        existing = []
        if os.path.exists(RESULTS_FILE):
            with open(RESULTS_FILE, "r", encoding="utf-8") as fh:
                existing = json.load(fh)
        existing.append(record)
        with open(RESULTS_FILE, "w", encoding="utf-8") as fh:
            json.dump(existing, fh, indent=2, ensure_ascii=False)
    except Exception as exc:
        log(f"result save error: {exc}", "err")


# ── http ──
def new_session():
    s = requests.Session()
    s.headers.update({
        "user-agent": UA,
        "accept": "application/json",
        "origin": BASE,
        "referer": REGISTER_PAGE,
    })
    proxy = os.environ.get("PROXY") or os.environ.get("HTTPS_PROXY")
    if proxy:
        s.proxies.update({"http": proxy, "https": proxy})
    return s


def decode(response):
    """Every API response is wrapped as {"resp": "<base64 json>"}."""
    try:
        raw = response.json()
    except Exception:
        return {"statusCode": response.status_code, "message": response.text[:300]}
    try:
        if isinstance(raw, dict) and "resp" in raw:
            return json.loads(base64.b64decode(raw["resp"]).decode("utf-8"))
    except Exception:
        pass
    return raw


def sign(payload, data_key):
    """Byte-exact HMAC scheme the backend expects."""
    key = data_key[4:18]
    ts = int(time.time() * 1000)
    body = dict(payload)
    body["t"] = ts
    ts_b64 = base64.b64encode(str(ts).encode()).decode()
    body_b64 = base64.b64encode(json.dumps(body, separators=(",", ":")).encode()).decode()
    msg = ts_b64 + "." + body_b64
    digest = hmac.new(key.encode(), msg.encode(), hashlib.sha256).hexdigest()
    wrapped = base64.b64encode(digest.encode()).decode()
    v = random.randint(1, 6)
    s_len = random.randint(2, 8)
    noise = "".join(random.choice(SIGN_ALPHABET) for _ in range(s_len))
    sig = str(s_len) + str(v) + wrapped[:v] + noise + wrapped[v:]
    return ts, ts_b64 + "." + body_b64 + "." + sig


# ─────────────────────────── captcha ───────────────────────────
def solve_turnstile():
    """Returns (token, user_agent). The UA must be replayed on register."""
    payload = {
        "clientKey": SOLVERCF_CLIENT_KEY,
        "task": {
            "type": "TurnstileTask",
            "websiteUrl": REGISTER_PAGE,
            "websiteKey": SITE_KEY,
        },
    }
    created = requests.post(SOLVERCF_CREATE_URL, json=payload, timeout=30).json()
    if created.get("errorId") not in (0, None) or not created.get("taskId"):
        raise RuntimeError(f"solver createTask failed: {created.get('errorDescription') or created}")
    task_id = created["taskId"]

    deadline = time.time() + SOLVE_TIMEOUT
    while time.time() < deadline:
        time.sleep(1.5)
        res = requests.post(SOLVERCF_RESULT_URL,
                            json={"clientKey": SOLVERCF_CLIENT_KEY, "taskId": task_id},
                            timeout=30).json()
        status = res.get("status")
        if status == "ready":
            sol = res.get("solution") or {}
            token = sol.get("token")
            if not token:
                raise RuntimeError("solver returned empty token")
            return token, (sol.get("userAgent") or UA)
        if status in ("failed", "expired"):
            raise RuntimeError(f"solver task {status}")
    raise TimeoutError("turnstile solve timed out")


# ─────────────────────────── api steps ───────────────────────────
def create_session():
    s = new_session()
    r = s.post(f"{BASE}/api/users", json={}, timeout=20)
    d = decode(r)
    if not d or d.get("statusCode") != 200 or not d.get("userKey") or not d.get("dataKey"):
        raise RuntimeError(f"create user failed: {d}")
    s.cookies.set("gold-drop-id", str(d["userKey"]), domain="golddropgolddhamaka.com")
    return s, d["userKey"], d["dataKey"]


def get_start(session, user_key):
    r = session.post(
        f"{BASE}/api/users/get-start/{user_key}",
        data="",
        headers={"content-type": "application/json", "referer": BASE + "/"},
        timeout=20,
    )
    d = decode(r)
    if not d or d.get("statusCode") != 200:
        raise RuntimeError(f"get-start failed: {d}")
    return d


def register(session, user_key, data_key, mobile, name, email, pincode, token, ua=None):
    if ua:
        session.headers["user-agent"] = ua
    payload = {
        "name": name,
        "mobile": mobile,
        "email": email,
        "pincode": str(pincode),
        "code": BATCH_CODE,
        "terms_accepted": "1",
        "userKey": str(user_key),
        "token": token,
    }
    ts, data_field = sign(payload, data_key)
    r = session.post(
        f"{BASE}/api/users/register/{user_key}?t={ts}",
        data={"data": data_field},
        files={"img": ("photo.jpg", TINY_JPEG, "image/jpeg")},
        headers={"origin": BASE, "referer": REGISTER_PAGE},
        timeout=30,
    )
    d = decode(r)
    if not d or d.get("statusCode") != 200:
        raise RuntimeError(f"register failed: {d}")
    return d


def verify_otp(session, user_key, data_key, otp):
    ts, data_field = sign({"otp": str(otp), "userKey": str(user_key)}, data_key)
    r = session.post(
        f"{BASE}/api/users/verify-otp/{user_key}?t={ts}",
        json={"data": data_field},
        headers={"content-type": "application/json", "referer": BASE + "/otp"},
        timeout=30,
    )
    d = decode(r)
    if not d or d.get("statusCode") != 200:
        raise RuntimeError(f"verify failed: {d}")
    return d


# ─────────────────────────── error classes ───────────────────────────
def is_token_error(text):
    low = str(text).lower()
    return "messageid': 'token'" in low or "messageid: token" in low or "security check" in low


def is_pincode_error(text):
    low = str(text).lower()
    return "messageid" in low and "pincode" in low


def is_used_error(text):
    low = str(text).lower()
    return any(k in low for k in (
        "try again tomorrow", "same number", "participation", "already registered",
        "already participated", "already used", "otp limit",
    ))


def is_network_error(text):
    low = str(text).lower()
    return any(k in low for k in (
        "connection", "timed out", "timeout", "proxy", "max retries", "tunnel",
        "ssl", "remote end closed",
    ))


# ─────────────────────────── one session ───────────────────────────
def run_session(mobile):
    record = {
        "mobile": mobile,
        "status": "failed",
        "attempts": 0,
        "timestamp": now_iso(),
        "error": "",
    }

    for attempt in range(1, MAX_ATTEMPTS + 1):
        record["attempts"] = attempt
        net_tries = 0
        s = None
        try:
            while True:
                try:
                    s, user_key, data_key = create_session()
                    get_start(s, user_key)
                    break
                except Exception as exc:
                    if is_network_error(exc) and net_tries < len(NET_BACKOFF):
                        delay = NET_BACKOFF[net_tries]
                        net_tries += 1
                        log(f"network retry {net_tries}/{len(NET_BACKOFF)} in {delay}s", "warn")
                        time.sleep(delay)
                        continue
                    raise

            name = random_name()
            email = random_email(name)
            pincode = next_pincode()
            log(f"attempt {attempt}: {name} / {email} / {pincode}")

            token, solver_ua = solve_turnstile()
            log(f"token solved ({len(token)} chars)", "ok")

            register(s, user_key, data_key, mobile, name, email, pincode, token, solver_ua)
            log(f"OTP sent to {mobile} ({email})", "win")

            record.update({
                "status": "otp_sent",
                "name": name,
                "email": email,
                "pincode": pincode,
                "user_key": user_key,
                "data_key": data_key,
            })

            otp = Prompt.ask("OTP from SMS - blank to skip", default="").strip()
            if re.fullmatch(r"[0-9]{6}", otp):
                try:
                    d = verify_otp(s, user_key, data_key, otp)
                    record["result"] = d
                    win = d.get("win_type") not in (None, "", "none") or d.get("reward") is not None
                    record["status"] = "win" if win else "no_reward"
                    log(f"verified -> win_type={d.get('win_type')}", "win" if win else "info")
                    console.print_json(json.dumps(d))
                except Exception as exc:
                    log(f"verify error: {exc}", "err")
            else:
                log("OTP skipped, number left unverified", "warn")

            return record

        except Exception as exc:
            error = str(exc)
            record["error"] = error

            if is_pincode_error(error):
                reject_pincode(record.get("pincode"))
                log("pincode rejected, retrying", "warn")
                continue
            if is_token_error(error):
                log("turnstile token rejected, retrying", "warn")
                continue
            if is_used_error(error):
                log("number already used today", "warn")
                record["status"] = "already_used"
                return record

            log(f"error: {error}", "err")
        finally:
            if s is not None:
                try:
                    s.close()
                except Exception:
                    pass

    return record


def summary(record):
    table = Table(title="session result", box=box.SIMPLE_HEAVY, border_style="cyan")
    table.add_column("mobile")
    table.add_column("status")
    table.add_column("email")
    table.add_column("pincode")
    color = {"otp_sent": "green", "win": "bright_cyan",
             "no_reward": "yellow", "already_used": "yellow"}.get(record.get("status"), "red")
    table.add_row(record.get("mobile", "?"), f"[{color}]{record.get('status')}[/]",
                  record.get("email", "-"), str(record.get("pincode", "-")))
    console.print(table)


# ─────────────────────────── main ───────────────────────────
def main():
    global BATCH_CODE
    load_rejected()
    banner()
    show_config()

    while True:
        console.print()
        raw = Prompt.ask("[bold]mobile number[/] (10 digits, 'c' = batch code, 'q' = quit)",
                         default="")
        if raw.strip().lower() == "q":
            return
        if raw.strip().lower() == "c":
            BATCH_CODE = Prompt.ask("batch code", default=BATCH_CODE).strip()
            show_config()
            continue

        digits = re.sub(r"[^0-9]", "", raw)[-10:]
        if not re.fullmatch(r"[6-9][0-9]{9}", digits):
            log("invalid number - must be 10 digits starting 6-9", "err")
            continue

        record = run_session(digits)
        save_result(record)
        summary(record)

        if not Confirm.ask("new session", default=True):
            return


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        console.print("\n[yellow]stopped[/]")
        sys.exit(0)