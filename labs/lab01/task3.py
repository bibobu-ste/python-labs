import csv
import hashlib
import json
import os
from datetime import datetime, timezone
from functools import wraps

VARIANT = 9
MIN_LENGTH = 13
SALT = str(VARIANT).zfill(5)

DATA_DIR = os.path.join("..", "lab01", "data")
USERS_CSV = os.path.join(DATA_DIR, "users.csv")
LOG_JSON = os.path.join(DATA_DIR, "log.json")


class ValidationError(Exception):
    pass


def generate_hash(password: str, salt: str = "00000") -> str:
    if not password or not salt:
        raise ValueError("password and salt must not be empty")
    if len(password) < MIN_LENGTH:
        raise ValidationError(f"password must be at least {MIN_LENGTH} characters")
    return hashlib.sha224((password + salt).encode()).hexdigest()


def log_event(func):
    @wraps(func)
    def wrapper(*args, **kwargs):
        username = args[0] if args else kwargs.get("username")
        status = "failure"
        try:
            result = func(*args, **kwargs)
            status = "success" if result else "failure"
        finally:
            event = {
                "event": "login",
                "user": username,
                "result": status,
                "timestamp": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S"),
                "args": list(args),
                "kwargs": kwargs,
            }
            os.makedirs(DATA_DIR, exist_ok=True)
            try:
                with open(LOG_JSON, "r", encoding="utf-8") as f:
                    events = json.load(f)
            except (FileNotFoundError, json.JSONDecodeError):
                events = []
            events.append(event)
            with open(LOG_JSON, "w", encoding="utf-8") as f:
                json.dump(events, f, indent=2, ensure_ascii=False)
        return result

    return wrapper


users_to_register = (
    ("cloud_architect", "Cl0ud@Arch2024!"),
    ("devops_engineer", "D3vOps#Pipeline9"),
    ("qa_tester", "QA_T3st!ngSuite"),
    ("partner_access", "P@rtner$Access24"),
    ("security_admin", "S3cur1ty@Admin!"),
    ("backend_dev", "B@ckend_Dev2024"),
    ("frontend_dev", "Fr0nt3nd@Dev!"),
    ("db_admin", "D@tabase_Admin9"),
    ("network_eng", "N3tw0rk@Eng2024"),
    ("intern_user", "short"),
)


def create_user(username, password):
    return username, generate_hash(password, SALT)


def create_users(users_list):
    os.makedirs(DATA_DIR, exist_ok=True)
    rows = []
    for username, password in users_list:
        try:
            rows.append(create_user(username, password))
        except (ValidationError, ValueError) as e:
            print(f"skip {username}: {e}")

    with open(USERS_CSV, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerows(rows)


def read_users_db():
    with open(USERS_CSV, "r", encoding="utf-8") as f:
        return [tuple(row) for row in csv.reader(f) if row]


def print_users_db(users_db):
    print(f"{'Username':<20}{'Hash':<60}")
    print("-" * 80)
    for username, hash_value in users_db:
        print(f"{username:<20}{hash_value:<60}")


@log_event
def login(username: str, password: str) -> bool:
    if not username or not password:
        raise ValueError("username and password must not be empty")

    users_db = read_users_db()
    users_dict = dict(users_db)

    if username not in users_dict:
        return False

    return generate_hash(password, SALT) == users_dict[username]


def main():
    try:
        create_users(users_to_register)
    except (OSError, FileNotFoundError, PermissionError) as e:
        print(f"file error: {e}")
        return

    try:
        users_db = read_users_db()
    except (OSError, FileNotFoundError, PermissionError) as e:
        print(f"file error: {e}")
        return

    print_users_db(users_db)
    print()

    attempts = [
        ("cloud_architect", "Cl0ud@Arch2024!"),
        ("cloud_architect", "wrong_password"),
        ("no_such_user", "whatever12345"),
        ("qa_tester", ""),
    ]

    for username, password in attempts:
        try:
            result = login(username, password)
            print(f"login {username} -> {'ALLOW' if result else 'DENY'}")
        except (ValidationError, ValueError) as e:
            print(f"login {username} -> DENY ({e})")
        except (OSError, FileNotFoundError, PermissionError) as e:
            print(f"login {username} -> ERROR ({e})")


if __name__ == "__main__":
    main()
