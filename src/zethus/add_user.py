"""Add a user: python -m zethus.add_user person@example.com"""

import getpass
import os
import sys

from zethus.db import open_db
from zethus.users import Users, hash_password

MIN_PASSWORD_LENGTH = 12


def main() -> None:
    if len(sys.argv) != 2 or "@" not in sys.argv[1]:
        raise SystemExit("give one email address")
    email = sys.argv[1]
    password = getpass.getpass("Password: ")
    if len(password) < MIN_PASSWORD_LENGTH:
        raise SystemExit(f"the password must have at least {MIN_PASSWORD_LENGTH} characters")
    if getpass.getpass("Password again: ") != password:
        raise SystemExit("the passwords are not the same")
    users = Users(open_db(os.environ.get("ZETHUS_DB_PATH", "zethus.sqlite3")))
    if not users.add(email, hash_password(password)):
        raise SystemExit(f"{email} is already a user")
    print(f"added {email}")


if __name__ == "__main__":
    main()
