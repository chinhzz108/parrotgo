"""Explicit, isolated dashboard demo launcher; never reads local provider secrets."""
import argparse
import os
from pathlib import Path


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--port', type=int, default=8000)
    args = parser.parse_args()
    root = Path.cwd()/'.tmp'/'dashboard-demo'
    root.mkdir(parents=True, exist_ok=True)
    os.environ.update(LLM_MODE='mock', MAP_MODE='mock', RAG_ENABLED='false', DASHBOARD_ENABLED='true',
                      DASHBOARD_MODE='demo', CUSTOMER_AUTH_ENABLED='false', APP_ENV='local', PERSISTENT_DB_PATH=str(root/'booking.sqlite3'),
                      ADMISSION_DB_PATH=str(root/'admission.sqlite3'), GEO_DATA_PATH=str(root/'places.json'),
                      DASHBOARD_ALLOWED_EMAILS='operator@example.test', DASHBOARD_ORIGIN=f'http://127.0.0.1:{args.port}',
                      CUSTOMER_ORIGIN=f'http://127.0.0.1:{args.port}')
    from src.db.sqlite_manager import SQLiteManager
    from src.db.dashboard_migrations import backup_database, migrate_dashboard
    import time
    db = str(root/'booking.sqlite3')
    existed = Path(db).exists()
    SQLiteManager(db)
    if existed:
        backup_database(db,str(root/f'backup-{time.time_ns()}.sqlite3'))
    migrate_dashboard(db)
    # A short, self-generated sample for the offline audio preview only.
    import math
    import struct
    import wave
    music = root/'hold-sample.wav'
    if not music.exists():
        rate = 24000
        with wave.open(str(music),'wb') as sound:
            sound.setnchannels(1)
            sound.setsampwidth(2)
            sound.setframerate(rate)
            sound.writeframes(b''.join(struct.pack('<h',int(1200*math.sin(2*math.pi*(220,330,440,330)[(i//rate)%4]*i/rate))) for i in range(rate*8)))
    os.environ['HOLD_MUSIC_PATH'] = str(music)
    # Settings were loaded while initializing SQLiteManager.
    from src.config import settings
    settings.HOLD_MUSIC_PATH = str(music)
    # Load demo catalog without the runner's production snapshot side effects.
    import json
    from src.db.in_memory_cache import geo_cache
    geo_cache.upsert_dataset(json.loads((Path(__file__).parents[2]/'data/seed_data/places.json').read_text(encoding='utf-8')))
    import uvicorn
    uvicorn.run('src.web.server:app',host='127.0.0.1',port=args.port,proxy_headers=False)


if __name__ == '__main__':
    main()
