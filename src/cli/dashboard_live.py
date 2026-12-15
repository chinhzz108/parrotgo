"""Run real dashboard locally after explicit migration; no provider fallback."""
import argparse
import os


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--port',type=int,default=8000)
    args=parser.parse_args()
    os.environ.update(DASHBOARD_ENABLED='true',DASHBOARD_MODE='live',APP_ENV='local')
    from src.config import settings
    from src.db.dashboard_store import DashboardStore
    DashboardStore(settings.PERSISTENT_DB_PATH).check_schema()
    if not settings.GOOGLE_CLIENT_ID or not settings.GOOGLE_CLIENT_SECRET or not settings.DASHBOARD_ALLOWED_EMAILS:
        parser.error('Configure Google OAuth and allowed operator emails')
    import uvicorn
    uvicorn.run('src.web.server:app',host='127.0.0.1',port=args.port,proxy_headers=False)


if __name__=='__main__':
    main()
