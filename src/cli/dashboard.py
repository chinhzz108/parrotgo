"""Backup and migrate an existing booking database, without loading providers."""

import argparse

from src.db.dashboard_migrations import backup_database, migrate_dashboard, migrate_admission


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--db', required=True, help='Existing persistent SQLite database')
    parser.add_argument('--backup', required=True, help='New backup path; must not exist')
    parser.add_argument('--import-history', action='store_true')
    parser.add_argument('--admission-db', help='Existing shared admission database to upgrade')
    parser.add_argument('--admission-backup', help='New admission backup path')
    args = parser.parse_args(argv)
    if bool(args.admission_db) != bool(args.admission_backup):
        parser.error('--admission-db and --admission-backup must be used together')
    if args.admission_db:
        backup_database(args.admission_db, args.admission_backup)
    backup_database(args.db, args.backup)
    version = migrate_dashboard(args.db)
    if args.admission_db:
        migrate_admission(args.admission_db)
    print(f'Dashboard schema version {version}; backup: {args.backup}')
    if args.import_history:
        from src.db.dashboard_store import DashboardStore
        from src.services.dashboard_history import import_history
        print(f'Imported legacy calls: {import_history(DashboardStore(args.db))}')


if __name__ == '__main__':
    main()
