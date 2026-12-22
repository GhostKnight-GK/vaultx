"""Input validation and formatting."""

import re

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
USERNAME_RE = re.compile(r"^[a-z0-9_.-]{3,30}$")


def password_errors(password: str, confirm: str, username: str = "") -> list[str]:
    errors = []
    if len(password) < 10:
        errors.append("Password needs at least 10 characters.")
    if len(password.encode()) > 72:  # bcrypt's limit
        errors.append("Password is too long (72 bytes at most).")
    if not (re.search(r"[A-Za-z]", password) and re.search(r"\d", password)):
        errors.append("Password needs both letters and numbers.")
    if username and username in password.lower():
        errors.append("Password must not contain your username.")
    if password != confirm:
        errors.append("Passwords do not match.")
    return errors


def registration_errors(full_name, email, username, password, confirm) -> list[str]:
    errors = []
    if not 2 <= len(full_name) <= 80:
        errors.append("Enter your full name (2 to 80 characters).")
    if len(email) > 254 or not EMAIL_RE.match(email):
        errors.append("Enter a valid email address.")
    if not USERNAME_RE.match(username):
        errors.append("Username: 3 to 30 characters, using a-z, 0-9, dot, dash or underscore.")
    return errors + password_errors(password, confirm, username)


def human_size(size: int) -> str:
    value = float(size)
    for unit in ("B", "KB", "MB"):
        if value < 1024:
            return f"{value:.0f} {unit}" if unit == "B" else f"{value:.1f} {unit}"
        value /= 1024
    return f"{value:.1f} GB"
