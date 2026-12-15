"""Activate a tested local image on ai20k without schema/provider changes.

Run on the VPS with sudo. Source/config backups remain on that host; no secrets
are printed. The installed autodeploy helper owns Caddy/Compose operations.
"""
import argparse
import datetime
import importlib.util
import json
from pathlib import Path
import re
import shutil
import sqlite3
import subprocess
import time


def set_value(text,name,value):
    pattern=re.compile(r'(?m)^'+re.escape(name)+r'=.*$')
    if len(pattern.findall(text))>1: raise ValueError('Duplicate setting: '+name)
    return pattern.sub(lambda _:name+'='+value,text) if pattern.search(text) else text.rstrip()+'\n'+name+'='+value+'\n'


def activate(image,backup,config_path='/etc/parrotgo-autodeploy.json'):
    if not re.fullmatch(r'parrotgo:addressbridge-[A-Za-z0-9_-]+',image): raise ValueError('Expected a tested local AddressBridge image')
    spec=importlib.util.spec_from_file_location('host_autodeploy','/opt/parrotgo-autodeploy/autodeploy.py')
    module=importlib.util.module_from_spec(spec); spec.loader.exec_module(module)
    config=json.loads(Path(config_path).read_text(encoding='utf-8'))
    d=module.Deployer(config)
    import fcntl
    backup=Path(backup).resolve()
    backup.mkdir(parents=True,exist_ok=False,mode=0o700)
    status={'image':image,'phase':'preflight','started_at':datetime.datetime.now(datetime.timezone.utc).isoformat()}
    def record(phase,**values):
        status.update(phase=phase,**values)
        (backup/'status.json').write_text(json.dumps(status,indent=2),encoding='utf-8')
        print('AddressBridge activation: '+phase,flush=True)
    timer='parrotgo-autodeploy.timer'
    status['timer_was_enabled']=subprocess.run(['systemctl','is-enabled',timer],capture_output=True,text=True).stdout.strip()
    status['timer_was_active']=subprocess.run(['systemctl','is-active',timer],capture_output=True,text=True).stdout.strip()
    module.run(['systemctl','disable','--now',timer])
    deadline=time.monotonic()+120
    while subprocess.run(['systemctl','is-active','--quiet','parrotgo-autodeploy.service']).returncode==0:
        if time.monotonic()>deadline: raise RuntimeError('Autodeploy still active; not interrupted')
        time.sleep(2)
    with (Path(config['state_dir'])/'deploy.lock').open('w') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        if not d.healthy(): raise RuntimeError('Production is not healthy')
        original=Path(config['caddyfile']).read_text(encoding='utf-8')
        maintenance=module.maintenance_config(original,config['customer_host'])
        env_path=d.root/'.env'
        original_env=env_path.read_text(encoding='utf-8')
        shutil.copy2(env_path,backup/'.env.before')
        (backup/'.env.before').chmod(0o600)
        (backup/'Caddyfile.before').write_text(original,encoding='utf-8')
        status['old_web_image']=module.run(['docker','inspect','parrotgo-production-parrotgo-web-1','--format','{{.Config.Image}}'])
        status['old_agent_image']=module.run(['docker','inspect','parrotgo-production-parrotgo-agent-1','--format','{{.Config.Image}}'])
        try:
            d.caddy_write(maintenance)
            record('draining')
            code=module.run(['curl','--max-time','15','-sS','-o','/dev/null','-w','%{http_code}',
                             '-X','POST','https://'+config['customer_host']+'/api/livekit/token'])
            if code!='503': raise RuntimeError('Maintenance not effective')
            deadline=time.monotonic()+900
            while d.active_leases():
                if time.monotonic()>deadline:
                    d.caddy_write(original)
                    record('deferred_active_calls')
                    return
                time.sleep(10)
            database=d.root/'data/parrotgo.db'
            if database.exists():
                with sqlite3.connect(database.as_uri()+'?mode=ro',uri=True) as source:
                    with sqlite3.connect(backup/'bookings.before.sqlite3') as target: source.backup(target)
            record('starting')
            changed=set_value(set_value(original_env,'PARROTGO_IMAGE',image),'ADDRESSBRIDGE_MODE','on')
            env_path.write_text(changed,encoding='utf-8')
            d.env['PARROTGO_IMAGE']=image
            d.compose('config','--quiet')
            d.compose('up','-d','--no-deps','parrotgo-web','parrotgo-agent')
            deadline=time.monotonic()+300
            while not d.healthy():
                if time.monotonic()>deadline: raise RuntimeError('New services did not become healthy')
                time.sleep(5)
            results={}
            probe="""import json, tempfile; from pathlib import Path
from src.config import settings
from src.cli.runner import SessionRunner
root=Path(tempfile.mkdtemp(prefix='addressbridge-check-'))
settings.GEO_DATA_PATH=str(root/'places.json')
runner=SessionRunner('0900000000','Synthetic check',db_path=str(root/'bookings.sqlite3'))
runner.handle_turn('Cho tôi xe 7 chỗ.')
s=runner.voice_snapshot()
assert s['addressbridge_mode']=='on' and s['addressbridge_version']
assert s['booking_slots']['vehicle_type']['value']=='oto_7_cho'
print(json.dumps({k:s[k] for k in ('addressbridge_mode','addressbridge_version','booking_status')}))
"""
            for service in ('parrotgo-web','parrotgo-agent'):
                results[service]=json.loads(d.compose('exec','-T',service,'python','-c',probe))
            if len({r['addressbridge_version'] for r in results.values()})!=1: raise RuntimeError('Catalog versions differ')
            for _ in range(6):
                time.sleep(5)
                if not d.healthy(): raise RuntimeError('Service unstable after startup')
            d.caddy_write(original)
            record('ready',sessions=results,timer='disabled_until_compatible_official_release',audio_verified=False)
        except BaseException:
            record('blocked_maintenance_retained')
            raise


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--image',required=True)
    parser.add_argument('--backup',required=True)
    parser.add_argument('--execute',action='store_true')
    args=parser.parse_args()
    if not args.execute: raise SystemExit('Use --execute only for a tested image and an authorized deployment')
    activate(args.image,args.backup)


if __name__=='__main__': main()
