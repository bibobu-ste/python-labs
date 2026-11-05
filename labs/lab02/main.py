"""Entry point: python -m labs.lab02.main {demo,analyze} ..."""

import argparse
import sys
from datetime import timedelta

from labs.lab02 import lab02_task2
from labs.lab02.lab02_task1 import SESSION_TIMEOUT_SEC, Admin, UserAccount


def demo() -> None:
    admin = Admin("alice", "alice_admin@corp.ua", "S3cret!pass")
    acc = UserAccount(admin)

    print("--- login ---")
    print("wrong password:", acc.login("alice", "nope", "10.0.0.5"))
    print("correct password:", acc.login("alice", "S3cret!pass", "10.0.0.5"))
    print("authenticated:", acc.is_authenticated())

    print("--- email validation ---")
    for value in ("alice_new@corp.ua", "1bad@corp.ua", "no-dot@localhost"):
        try:
            admin.email = value
            print("accepted:", value)
        except ValueError as e:
            print("rejected:", e)

    print("--- admin permissions ---")
    admin.grant_permission("read_logs")
    admin.grant_permission("ban_user")
    admin.revoke_permission("ban_user")
    print(admin, "| has read_logs:", admin.has_permission("read_logs"))

    print("--- timeout ---")
    acc["session"].last_activity -= timedelta(seconds=SESSION_TIMEOUT_SEC + 1)
    print("authenticated after timeout:", acc.is_authenticated())

    print("--- logout ---")
    acc.login("alice", "S3cret!pass", "10.0.0.5")
    acc.logout()
    print("authenticated after logout:", acc.is_authenticated())

    print("--- audit log ---")
    acc["audit"].show_all()


def main() -> int:
    parser = argparse.ArgumentParser(prog="labs.lab02.main")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("demo", help="task 1: user/session/audit demo")
    lab02_task2.add_args(
        sub.add_parser(
            "analyze", help="task 2: HTTP security headers audit (variant 9)"
        )
    )
    args = parser.parse_args()
    if args.command == "demo":
        demo()
        return 0
    return lab02_task2.run(args)


if __name__ == "__main__":
    sys.exit(main())
