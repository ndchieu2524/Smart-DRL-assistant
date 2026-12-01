"""Tài khoản người dùng trên SQLite: đăng ký/đăng nhập, phiên cookie, profile, nối Google.

Bảng (tạo idempotent, cùng file DB với dữ liệu app):
  users        — tài khoản (password hash PBKDF2 hoặc Google sub)
  sessions     — phiên đăng nhập (token cookie HttpOnly)
  app_settings — cài đặt server (vd. Google Client ID)
"""
from __future__ import annotations

import hashlib
import re
import secrets
import sqlite3
from datetime import datetime, timedelta, timezone
from typing import Optional

from drl import config, database

SESSION_DAYS = 30
_PBKDF2_ITERS = 260_000
_USERNAME_RE = re.compile(r"^[a-z0-9_.]{3,24}$")

# màu avatar theo bảng màu app
_AVATAR_COLORS = ["#0077B6", "#0096C7", "#00B4D8", "#023E8A", "#2BB673", "#8E24AA"]


def _conn() -> sqlite3.Connection:
    conn = database.get_connection(config.DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_auth() -> None:
    with _conn() as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT UNIQUE NOT NULL,
                password_hash TEXT,
                display_name TEXT NOT NULL,
                email TEXT NOT NULL DEFAULT '',
                avatar_color TEXT NOT NULL DEFAULT '#0077B6',
                google_sub TEXT UNIQUE,
                google_picture TEXT NOT NULL DEFAULT '',
                created_at TEXT NOT NULL,
                last_login TEXT
            );
            CREATE TABLE IF NOT EXISTS sessions (
                token TEXT PRIMARY KEY,
                user_id INTEGER NOT NULL,
                created_at TEXT NOT NULL,
                expires_at TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS app_settings (
                key TEXT PRIMARY KEY,
                value TEXT NOT NULL
            );
            """
        )


# ---------------------------------------------------------------- helpers
def _now() -> datetime:
    return datetime.now(timezone.utc)


def _iso(dt: datetime) -> str:
    return dt.strftime("%Y-%m-%dT%H:%M:%SZ")


def _hash_password(password: str, salt: Optional[str] = None) -> str:
    salt = salt or secrets.token_hex(16)
    dk = hashlib.pbkdf2_hmac(
        "sha256", password.encode("utf-8"), salt.encode("utf-8"), _PBKDF2_ITERS
    )
    return f"pbkdf2${_PBKDF2_ITERS}${salt}${dk.hex()}"


def verify_password(password: str, stored: str) -> bool:
    try:
        _, iters, salt, _ = stored.split("$")
        dk = hashlib.pbkdf2_hmac(
            "sha256", password.encode("utf-8"), salt.encode("utf-8"), int(iters)
        )
        return secrets.compare_digest(dk.hex(), stored.split("$")[3])
    except Exception:  # noqa: BLE001
        return False


def _public(row: sqlite3.Row | dict | None) -> Optional[dict]:
    if row is None:
        return None
    d = dict(row)
    d.pop("password_hash", None)
    d.pop("google_sub", None)
    d["has_password"] = bool(row["password_hash"]) if "password_hash" in row.keys() else False
    d["google_linked"] = bool(row["google_sub"]) if "google_sub" in row.keys() else False
    # chỉ trả sub dạng mask để biết đã nối
    return d


# ---------------------------------------------------------------- users
def create_user(username: str, password: str, display_name: str = "",
                email: str = "") -> dict:
    username = (username or "").strip().lower()
    if not _USERNAME_RE.match(username):
        raise ValueError("Tên đăng nhập:3-24 ký tự, gồm a-z,0-, _ hoặc .")
    if not password or len(password) < 6:
        raise ValueError("Mật khẩu tối thiểu6 ký tự.")
    display = (display_name or "").strip() or username
    color = _AVATAR_COLORS[sum(ord(c) for c in username) % len(_AVATAR_COLORS)]
    with _conn() as conn:
        try:
            cur = conn.execute(
                "INSERT INTO users (username, password_hash, display_name, email,"
                " avatar_color, created_at) VALUES (?,?,?,?,?,?)",
                (username, _hash_password(password), display, (email or "").strip(),
                 color, _iso(_now())),
            )
        except sqlite3.IntegrityError:
            raise ValueError("Tên đăng nhập đã tồn tại.")
        uid = cur.lastrowid
        row = conn.execute("SELECT * FROM users WHERE id=?", (uid,)).fetchone()
    return _public(row)


def find_user_by_username(username: str) -> Optional[sqlite3.Row]:
    with _conn() as conn:
        return conn.execute(
            "SELECT * FROM users WHERE username=?", ((username or "").strip().lower(),)
        ).fetchone()


def user_by_id(user_id: int) -> Optional[dict]:
    with _conn() as conn:
        row = conn.execute("SELECT * FROM users WHERE id=?", (user_id,)).fetchone()
    return _public(row)


def authenticate(username: str, password: str) -> dict:
    row = find_user_by_username(username)
    if row is None or not row["password_hash"] or not verify_password(password, row["password_hash"]):
        raise ValueError("Sai tên đăng nhập hoặc mật khẩu.")
    _touch_login(row["id"])
    return _public(row)


def _touch_login(user_id: int) -> None:
    with _conn() as conn:
        conn.execute("UPDATE users SET last_login=? WHERE id=?", (_iso(_now()), user_id))


def update_profile(user_id: int, display_name: Optional[str] = None,
                   email: Optional[str] = None, avatar_color: Optional[str] = None) -> dict:
    sets, args = [], []
    if display_name is not None:
        name = display_name.strip()
        if not name:
            raise ValueError("Tên hiển thị không được rỗng.")
        if len(name) >60:
            raise ValueError("Tên hiển thị tối đa60 ký tự.")
        sets.append("display_name=?"); args.append(name)
    if email is not None:
        sets.append("email=?"); args.append(email.strip())
    if avatar_color is not None and re.match(r"^#[0-9a-fA-F]{6}$", avatar_color):
        sets.append("avatar_color=?"); args.append(avatar_color)
    if not sets:
        return user_by_id(user_id)  # type: ignore[return-value]
    args.append(user_id)
    with _conn() as conn:
        conn.execute(f"UPDATE users SET {', '.join(sets)} WHERE id=?", args)
    return user_by_id(user_id)  # type: ignore[return-value]


def change_password(user_id: int, old_password: str, new_password: str) -> None:
    with _conn() as conn:
        row = conn.execute("SELECT password_hash FROM users WHERE id=?", (user_id,)).fetchone()
    if row is None:
        raise ValueError("Không tìm thấy tài khoản.")
    if not row["password_hash"]:
        raise ValueError("Tài khoản này dùng Google — chưa có mật khẩu để đổi.")
    if not verify_password(old_password, row["password_hash"]):
        raise ValueError("Mật khẩu cũ không đúng.")
    if not new_password or len(new_password) <6:
        raise ValueError("Mật khẩu mới tối thiểu6 ký tự.")
    with _conn() as conn:
        conn.execute("UPDATE users SET password_hash=? WHERE id=?",
                     (_hash_password(new_password), user_id))


def set_password(user_id: int, password: str) -> None:
    if not password or len(password) <6:
        raise ValueError("Mật khẩu tối thiểu6 ký tự.")
    with _conn() as conn:
        conn.execute("UPDATE users SET password_hash=? WHERE id=?",
                     (_hash_password(password), user_id))


def delete_account(user_id: int, password: Optional[str] = None) -> None:
    with _conn() as conn:
        row = conn.execute("SELECT password_hash FROM users WHERE id=?", (user_id,)).fetchone()
        if row is None:
            raise ValueError("Không tìm thấy tài khoản.")
        if row["password_hash"]:
            if not password or not verify_password(password, row["password_hash"]):
                raise ValueError("Mật khẩu xác nhận không đúng.")
        conn.execute("DELETE FROM sessions WHERE user_id=?", (user_id,))
        conn.execute("DELETE FROM users WHERE id=?", (user_id,))


# ---------------------------------------------------------------- phiên
def create_session(user_id: int) -> str:
    token = secrets.token_urlsafe(32)
    now = _now()
    with _conn() as conn:
        conn.execute(
            "INSERT INTO sessions (token, user_id, created_at, expires_at) VALUES (?,?,?,?)",
            (token, user_id, _iso(now), _iso(now + timedelta(days=SESSION_DAYS))),
        )
    return token


def user_by_token(token: Optional[str]) -> Optional[dict]:
    if not token:
        return None
    with _conn() as conn:
        row = conn.execute(
            "SELECT u.* FROM sessions s JOIN users u ON u.id = s.user_id"
            " WHERE s.token=? AND s.expires_at > ?",
            (token, _iso(_now())),
        ).fetchone()
    return _public(row)


def revoke_token(token: Optional[str]) -> None:
    if not token:
        return
    with _conn() as conn:
        conn.execute("DELETE FROM sessions WHERE token=?", (token,))


# ---------------------------------------------------------------- Google
def get_setting(key: str) -> str:
    with _conn() as conn:
        row = conn.execute("SELECT value FROM app_settings WHERE key=?", (key,)).fetchone()
    return row["value"] if row else ""


def set_setting(key: str, value: str) -> None:
    with _conn() as conn:
        conn.execute(
            "INSERT INTO app_settings (key, value) VALUES (?,?)"
            " ON CONFLICT(key) DO UPDATE SET value=excluded.value",
            (key, (value or "").strip()),
        )


def link_google(user_id: int, sub: str, email: str, name: str, picture: str = "") -> None:
    with _conn() as conn:
        owner = conn.execute(
            "SELECT id FROM users WHERE google_sub=? AND id!=?", (sub, user_id)
        ).fetchone()
        if owner:
            raise ValueError("Google này đã gắn với tài khoản khác.")
        sets, args = ["google_sub=?", "google_picture=?"], [sub, picture or ""]
        if email:
            sets.append("email=?"); args.append(email)
        args.append(user_id)
        conn.execute(f"UPDATE users SET {', '.join(sets)} WHERE id=?", args)


def unlink_google(user_id: int) -> None:
    with _conn() as conn:
        row = conn.execute("SELECT password_hash FROM users WHERE id=?", (user_id,)).fetchone()
        if row and not row["password_hash"]:
            raise ValueError(
                "Tài khoản chỉ dùng Google — hãy đặt mật khẩu trước khi ngắt kết nối."
            )
        conn.execute(
            "UPDATE users SET google_sub=NULL, google_picture='' WHERE id=?", (user_id,)
        )


def login_or_register_google(sub: str, email: str, name: str, picture: str = "") -> dict:
    """Tìm user theo google_sub → theo email → tạo mới. Trả về public dict."""
    with _conn() as conn:
        row = conn.execute("SELECT * FROM users WHERE google_sub=?", (sub,)).fetchone()
        if row is None and email:
            row = conn.execute(
                "SELECT * FROM users WHERE lower(email)=lower(?)", (email,)
            ).fetchone()
            if row is not None:  # ghép sub vào tài khoản cùng email
                conn.execute(
                    "UPDATE users SET google_sub=?, google_picture=? WHERE id=?",
                    (sub, picture or "", row["id"]),
                )
                row = conn.execute("SELECT * FROM users WHERE id=?", (row["id"],)).fetchone()
        if row is None:
            base = re.sub(r"[^a-z0-9_.]", "", (email.split("@")[0] if email else "").lower())
            base = base or ("g" + sub[:8])
            username = base[:20]
            n =1
            while conn.execute(
                "SELECT1 FROM users WHERE username=?", (username,)
            ).fetchone():
                n +=1
                username = f"{base[:18]}{n}"
            color = _AVATAR_COLORS[sum(ord(c) for c in username) % len(_AVATAR_COLORS)]
            cur = conn.execute(
                "INSERT INTO users (username, display_name, email, avatar_color,"
                " google_sub, google_picture, created_at) VALUES (?,?,?,?,?,?,?)",
                (username, (name or email or username)[:60], email or "", color,
                 sub, picture or "", _iso(_now())),
            )
            row = conn.execute(
                "SELECT * FROM users WHERE id=?", (cur.lastrowid,)
            ).fetchone()
        uid = row["id"]
    _touch_login(uid)
    return user_by_id(uid)  # type: ignore[return-value]
