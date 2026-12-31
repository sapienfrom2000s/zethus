"""Add a user: python scripts/add_user.py person@example.com"""

import asyncio
import getpass
import sys

from zethus.db import open_db
from zethus.users import Users, hash_password

MIN_PASSWORD_LENGTH = 12


async def add_user(email: str, password_hash: str) -> bool:
    engine = open_db()
    added = await Users(engine).add(email, password_hash)
    await engine.dispose()
    return added


def main() -> None:
    if len(sys.argv) != 2 or "@" not in sys.argv[1]:
        raise SystemExit("give one email address")
    email = sys.argv[1]
    password = getpass.getpass("Password: ")
    if len(password) < MIN_PASSWORD_LENGTH:
        raise SystemExit(f"the password must have at least {MIN_PASSWORD_LENGTH} characters")
    if getpass.getpass("Password again: ") != password:
        raise SystemExit("the passwords are not the same")
    if not asyncio.run(add_user(email, hash_password(password))):
        raise SystemExit(f"{email} is already a user")
    print(f"added {email}")


if __name__ == "__main__":
    main()
