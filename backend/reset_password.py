"""
Give someone a new temporary password when nobody can sign in to do it.

Run it on the computer that runs the app:
    docker compose -f deployment/docker/docker-compose.yml exec backend python reset_password.py NAME
or, without Docker, from the backend folder:
    python reset_password.py NAME
"""

import secrets
import sys

from api.access import storage
from store.database import clean_username


def main(names: list) -> int:
    known = [a['username'] for a in storage.database.accounts()]
    if len(names) != 1 or clean_username(names[0]) not in known:
        print('Usage: python reset_password.py NAME')
        print('Accounts: ' + (', '.join(known) or 'none yet. Open the app to create the first one.'))
        return 1
    temporary = secrets.token_urlsafe(12)
    storage.database.set_password(clean_username(names[0]), temporary, must_change=True)
    print(f'Temporary password: {temporary}')
    print('They will be asked to choose their own when they sign in.')
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
