"""Rebuild a non-production database from a verified production snapshot.

Dry-run by default. With --apply the source is dumped (pg_dump + pg_restore --list
validation), the target database is dropped and recreated, and the dump is restored.
Production can never be the target.
"""
import argparse
import os
import shutil
import subprocess
import sys
from pathlib import Path

from sqlalchemy import create_engine, text
from sqlalchemy.engine import URL

from database import DATABASE_NAMES, get_database_url
from police_fire.refresh_data import backup_database, validate_backup_dump

TARGET_ENVIRONMENTS = ('development', 'dev', 'test')
SOURCE_ENVIRONMENTS = tuple(DATABASE_NAMES)


def assert_safe_targets(source, target):
    if target not in TARGET_ENVIRONMENTS:
        raise ValueError(f'Refusing to overwrite {target!r}; allowed targets: {TARGET_ENVIRONMENTS}')
    if DATABASE_NAMES[source] == DATABASE_NAMES[target]:
        raise ValueError('Source and target resolve to the same database')


def recreate_database(target_url):
    admin_url = target_url.set(database='postgres')
    engine = create_engine(admin_url, isolation_level='AUTOCOMMIT')
    name = target_url.database
    with engine.connect() as connection:
        connection.execute(
            text('SELECT pg_terminate_backend(pid) FROM pg_stat_activity '
                 'WHERE datname = :name AND pid <> pg_backend_pid()'), {'name': name})
        connection.execute(text(f'DROP DATABASE IF EXISTS "{name}"'))
        connection.execute(text(f'CREATE DATABASE "{name}"'))
    engine.dispose()


def restore_dump(dump_path, target_url):
    executable = shutil.which('pg_restore')
    if not executable:
        raise RuntimeError('pg_restore is required')
    env = os.environ.copy()
    env['PGPASSWORD'] = target_url.password or ''
    command = [executable, '--no-password', '--no-owner', '--no-privileges',
               '--host', target_url.host, '--port', str(target_url.port),
               '--username', target_url.username, '--dbname', target_url.database, str(dump_path)]
    result = subprocess.run(command, env=env, capture_output=True, text=True)
    if result.returncode:
        raise RuntimeError(f'pg_restore failed: {result.stderr[-500:]}')


def table_counts(url):
    engine = create_engine(url)
    with engine.connect() as connection:
        counts = {table: connection.execute(text(f'SELECT count(*) FROM public.{table}')).scalar()
                  for table in ('article', 'incident', 'charges', 'incident_location')}
    engine.dispose()
    return counts


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--env-file', help='Optional dotenv file with DATABASE_* settings')
    parser.add_argument('--source-environment', default='production', choices=SOURCE_ENVIRONMENTS)
    parser.add_argument('--target-environment', default='development', choices=TARGET_ENVIRONMENTS)
    parser.add_argument('--dump', type=Path, help='Restore this existing dump instead of creating one')
    parser.add_argument('--apply', action='store_true', help='Actually drop and recreate the target')
    args = parser.parse_args(argv)

    if args.env_file:
        from dotenv import load_dotenv
        load_dotenv(args.env_file, override=True)
    assert_safe_targets(args.source_environment, args.target_environment)
    target_url = get_database_url(args.target_environment)

    if not args.apply:
        print(f'DRY RUN: would dump {args.dump or args.source_environment} and replace '
              f'database {target_url.database!r}. Re-run with --apply.')
        return 0

    if args.dump:
        validate_backup_dump(args.dump)
        dump_path = args.dump
    else:
        engine = create_engine(get_database_url(args.source_environment))
        dump_path = backup_database(engine)
        engine.dispose()
    recreate_database(target_url)
    restore_dump(dump_path, target_url)
    print('Restored', dump_path, '->', target_url.database)
    print(table_counts(target_url))
    return 0


if __name__ == '__main__':
    sys.exit(main())
