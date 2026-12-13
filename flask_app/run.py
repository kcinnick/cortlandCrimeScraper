"""Start a loopback-only Flask preview (read-only unless --allow-writes is given)."""
import argparse
import os
import secrets
from pathlib import Path

from dotenv import load_dotenv


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--env-file', type=Path, default=Path('.env.local'))
    parser.add_argument('--environment', choices=['development', 'test', 'production'], default='development')
    parser.add_argument('--port', type=int, default=5000)
    parser.add_argument('--allow-writes', action='store_true',
                        help='Enable verify/delete/add routes behind an admin login (token from '
                             'FLASK_ADMIN_TOKEN, or generated and printed once).')
    args = parser.parse_args(argv)
    if not 1 <= args.port <= 65535:
        parser.error('Port must be between 1 and 65535')
    if args.env_file.exists():
        load_dotenv(args.env_file, override=True)
    os.environ['DATABASE_ENV'] = args.environment
    os.environ['APP_READ_ONLY'] = '0' if args.allow_writes else '1'
    if args.allow_writes and not os.getenv('FLASK_ADMIN_TOKEN'):
        os.environ['FLASK_ADMIN_TOKEN'] = secrets.token_urlsafe(16)
        print(f"Admin token for this run (sign in at /admin/login): {os.environ['FLASK_ADMIN_TOKEN']}", flush=True)
    from flask_app.app import app
    app.run(host='127.0.0.1', port=args.port, debug=False, use_reloader=False)


if __name__ == '__main__':
    main()

