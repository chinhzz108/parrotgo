"""Provider-free audio checks, persistent backup rotation and restore verification."""
import argparse
import datetime
import sqlite3
import wave
from contextlib import closing
from pathlib import Path
from src.db.dashboard_migrations import backup_database


def check_audio(path):
    try:
        audio = wave.open(str(path), 'rb')
    except wave.Error as exc:
        raise ValueError('File nhạc chờ không phải WAV hợp lệ') from exc
    with audio:
        if audio.getnchannels() not in (1, 2) or audio.getsampwidth() != 2 or audio.getcomptype() != 'NONE' or audio.getnframes() < 1:
            raise ValueError('Nhạc chờ phải là WAV mono hoặc stereo PCM16 không rỗng')
        expected = audio.getnframes()*audio.getnchannels()*2
        if len(audio.readframes(audio.getnframes())) != expected:
            raise ValueError('File âm thanh bị cắt cụt')


def verify_backup(path):
    uri = Path(path).resolve().as_uri()+'?mode=ro'
    with closing(sqlite3.connect(uri, uri=True)) as conn:
        if conn.execute('PRAGMA integrity_check').fetchone()[0] != 'ok':
            raise ValueError('SQLite integrity check failed')
        if conn.execute('PRAGMA foreign_key_check').fetchone():
            raise ValueError('SQLite foreign key check failed')


def rotate_backup(db, directory, now=None):
    now = now or datetime.datetime.now(datetime.timezone.utc)
    root = Path(directory).resolve()
    root.mkdir(parents=True, exist_ok=True)
    for prefix, period, keep in [('daily', now.strftime('%Y-%m-%d'), 7), ('weekly', now.strftime('%G-W%V'), 4)]:
        target = root / f'{prefix}-{period}.sqlite3'
        if not target.exists():
            backup_database(db, str(target))
        verify_backup(target)
        candidates = sorted(root.glob(prefix+'-*.sqlite3'), reverse=True)
        for old in candidates[keep:]:
            if old.parent.resolve() != root:
                raise ValueError('Unsafe rotation target')
            old.unlink()


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest='action', required=True)
    audio = sub.add_parser('check-audio'); audio.add_argument('--path', required=True)
    verify = sub.add_parser('verify-backup'); verify.add_argument('--path', required=True)
    backup = sub.add_parser('backup'); backup.add_argument('--db', required=True); backup.add_argument('--directory', required=True)
    args = parser.parse_args(argv)
    if args.action == 'check-audio': check_audio(args.path)
    elif args.action == 'verify-backup': verify_backup(args.path)
    else: rotate_backup(args.db, args.directory)
    print('OK: '+args.action)


if __name__ == '__main__':
    main()
