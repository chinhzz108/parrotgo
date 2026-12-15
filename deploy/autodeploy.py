"""VPS release poller. Standard library only; installed host copy is trusted.

No automatic database rollback. Failures after maintenance require explicit resume.
"""
import argparse
import datetime
import json
import os
from pathlib import Path
import re
import subprocess
import time


def run(args, *, cwd=None, env=None, input=None):
    result = subprocess.run(args, cwd=cwd, env=env, input=input, text=True,
                            stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=1800)
    if result.returncode:
        # Provider/Compose output may include secrets. Do not dump it to journal.
        raise RuntimeError('Command failed: ' + ' '.join(args[:3]))
    return result.stdout.strip()


def save(path, value):
    temp = path.with_suffix('.tmp')
    temp.write_text(json.dumps(value, indent=2), encoding='utf-8')
    temp.chmod(0o600)
    temp.replace(path)


def maintenance_config(text, host):
    if '# parrotgo-autodeploy-maintenance' in text or '@parrotgo_maintenance' in text:
        raise ValueError('Existing maintenance rule: finish manual deployment first')
    pattern = re.compile(r'(?m)^' + re.escape(host) + r'\s*\{\s*$')
    if len(pattern.findall(text)) != 1:
        raise ValueError('Expected exactly one customer domain block')
    block = '''
    # parrotgo-autodeploy-maintenance
    @parrotgo_autodeploy {
        method POST
        path /api/livekit/token /api/sessions /api/customer/answer
    }
    respond @parrotgo_autodeploy "Deployment in progress" 503
'''
    return pattern.sub(lambda match: match.group(0) + block, text, count=1)


def update_image(text, image):
    lines = text.splitlines()
    if sum(line.startswith('PARROTGO_IMAGE=') for line in lines) != 1:
        raise ValueError('Expected exactly one PARROTGO_IMAGE in .env')
    return '\n'.join('PARROTGO_IMAGE=' + image if line.startswith('PARROTGO_IMAGE=') else line
                     for line in lines) + '\n'


class Deployer:
    def __init__(self, config):
        self.config = config
        self.root = Path(config['deploy_dir']).resolve()
        self.state_dir = Path(config['state_dir']).resolve()
        self.state_dir.mkdir(parents=True, exist_ok=True, mode=0o700)
        self.state_path = self.state_dir / 'state.json'
        self.state = json.loads(self.state_path.read_text()) if self.state_path.exists() else {}
        self.env = os.environ.copy()
        self.env['COMPOSE_PROJECT_NAME'] = 'parrotgo-production'
        self.compose_file = self.root / 'docker-compose.production.yml'

    def record(self, phase, **values):
        self.state.update(values, phase=phase, updated_at=datetime.datetime.now(datetime.timezone.utc).isoformat())
        save(self.state_path, self.state)
        print('Deployment phase: ' + phase, flush=True)

    def compose(self, *args):
        return run(['docker', 'compose', '--project-directory', str(self.root),
                    '-f', str(self.compose_file), *args], cwd=self.root, env=self.env)

    def inspect(self, name):
        return {'State': json.loads(run(['docker', 'inspect', '--format', '{{json .State}}', name]))}

    def reload(self):
        caddy = self.config['caddy_container']
        run(['docker', 'exec', caddy, 'caddy', 'validate', '--config', '/etc/caddy/Caddyfile'])
        run(['docker', 'exec', caddy, 'caddy', 'reload', '--config', '/etc/caddy/Caddyfile'])

    def caddy_write(self, text):
        # In-place write preserves the inode of the existing file bind mount.
        Path(self.config['caddyfile']).write_text(text, encoding='utf-8')
        self.reload()

    def active_leases(self):
        code = "import sqlite3,time; c=sqlite3.connect('file:/app/data/admission.sqlite3?mode=ro',uri=True); print(c.execute('SELECT count(*) FROM admission WHERE expires>?',(time.time(),)).fetchone()[0])"
        return int(self.compose('run', '--rm', '--no-deps', 'maintenance', '-c', code))

    def healthy(self):
        web = self.inspect('parrotgo-production-parrotgo-web-1')['State']
        agent = self.inspect('parrotgo-production-parrotgo-agent-1')['State']
        rag = self.inspect('parrotgo-production-parrotgo-rag-1')['State']
        return (web.get('Health', {}).get('Status') == 'healthy'
                and rag.get('Health', {}).get('Status') == 'healthy'
                and agent['Running'] and not agent['Restarting'])

    def tick(self):
        if self.state.get('phase') not in (None, 'ready', 'idle', 'deferred'):
            raise RuntimeError('Deployment blocked/interrupted; use status and explicit resume')
        tag = self.config['release_tag']
        if not re.fullmatch(r'ghcr\.io/nvuoc/parrotgo:deploy-main', tag):
            raise ValueError('Unexpected release registry/repository')
        run(['docker', 'pull', tag])
        details = json.loads(run(['docker', 'image', 'inspect', tag]))[0]
        candidates = [ref for ref in details['RepoDigests'] if ref.startswith('ghcr.io/nvuoc/parrotgo@sha256:')]
        if len(candidates) != 1:
            raise ValueError('Cannot resolve immutable release digest')
        image = candidates[0]
        if self.state.get('image') == image:
            return
        self.env['PARROTGO_IMAGE'] = image
        self.compose('config', '--quiet')
        self.compose('run', '--rm', '--no-deps', 'maintenance', '-m', 'src.cli.production',
                     'check-audio', '--path', '/app/assets/audio/hold.wav')
        # Only an already completed production setup can opt in to automation.
        if not self.healthy():
            raise RuntimeError('Current production is not healthy; complete initial setup first')
        for name in ('parrotgo-web', 'parrotgo-voice-agent'):
            running = run(['docker', 'ps', '--filter', 'name=^/' + name + '$', '--format', '{{.Names}}'])
            if running:
                raise RuntimeError('Legacy writer still running: ' + name)
        original = Path(self.config['caddyfile']).read_text(encoding='utf-8')
        mounted = run(['docker', 'exec', self.config['caddy_container'], 'cat', '/etc/caddy/Caddyfile'])
        if mounted != original.strip():
            raise ValueError('Caddy file mount is stale; repair mount before enabling autodeploy')
        if 'reverse_proxy parrotgo-backend:8000' not in original:
            raise ValueError('Caddy must already target production backend')
        maintenance = maintenance_config(original, self.config['customer_host'])
        stamp = datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%d-%H%M%S-%f')
        snapshot = self.state_dir / ('caddy-' + stamp + '.txt')
        snapshot.write_text(original, encoding='utf-8')
        snapshot.chmod(0o600)
        self.record('maintenance', target=image, caddy_snapshot=str(snapshot))
        try:
            self.caddy_write(maintenance)
            # Confirm edge blocks new sessions before relying on the drain.
            code = run(['curl', '--max-time', '20', '-sS', '-o', '/dev/null', '-w', '%{http_code}',
                        '-X', 'POST', 'https://' + self.config['customer_host'] + '/api/livekit/token'])
            if code != '503':
                raise RuntimeError('Maintenance is not effective at public edge')
            deadline = time.monotonic() + self.config.get('drain_timeout', 900)
            while self.active_leases():
                if time.monotonic() >= deadline:
                    self.caddy_write(original)
                    self.record('deferred')
                    print('Active calls remain; retry at next timer tick', flush=True)
                    return
                time.sleep(10)
            self.record('stopping')
            self.compose('stop', '-t', '60', 'parrotgo-web', 'parrotgo-agent', 'parrotgo-rag')
            for name in ('parrotgo-production-parrotgo-web-1', 'parrotgo-production-parrotgo-agent-1', 'parrotgo-production-parrotgo-rag-1'):
                if self.inspect(name)['State']['Running']:
                    raise RuntimeError('Writer did not stop')
            self.record('migrating', backup='autodeploy-' + stamp + '.sqlite3')
            backup = '/backups/' + self.state['backup']
            self.compose('run', '--rm', '--no-deps', 'maintenance', '-m', 'src.cli.dashboard',
                         '--db', '/app/data/parrotgo.db', '--backup', backup,
                         '--admission-db', '/app/data/admission.sqlite3',
                         '--admission-backup', backup.removesuffix('.sqlite3')+'-admission.sqlite3', '--import-history')
            self.compose('run', '--rm', '--no-deps', 'maintenance', '-m', 'src.cli.production',
                         'verify-backup', '--path', backup)
            self.record('starting')
            self.compose('up', '-d', 'redis', 'parrotgo-rag', 'parrotgo-web', 'parrotgo-agent')
            deadline = time.monotonic() + self.config.get('health_timeout', 300)
            while not self.healthy():
                if time.monotonic() >= deadline:
                    raise RuntimeError('New services failed health checks')
                time.sleep(5)
            # Require stability, not just one transient running sample.
            for _ in range(6):
                time.sleep(5)
                if not self.healthy():
                    raise RuntimeError('New services are unstable')
            run(['docker', 'exec', self.config['caddy_container'], 'wget', '-qO-',
                 'http://parrotgo-backend:8000/api/health'])
            # Do not auto-replace Compose/Caddy from image: reviewed host contract stays fixed.
            env_path = self.root / '.env'
            env_path.write_text(update_image(env_path.read_text(encoding='utf-8'), image), encoding='utf-8')
            env_path.chmod(0o600)
            self.caddy_write(original)
            self.record('ready', image=image)
        except Exception:
            self.record('blocked')
            raise


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--config', default='/etc/parrotgo-autodeploy.json')
    parser.add_argument('action', choices=['tick', 'status', 'resume'])
    args = parser.parse_args()
    config = json.loads(Path(args.config).read_text(encoding='utf-8'))
    if args.action == 'status':
        # State is atomically replaced by save(); readers need no deployment lock.
        state_path = Path(config['state_dir']) / 'state.json'
        state = json.loads(state_path.read_text(encoding='utf-8')) if state_path.exists() else {}
        print(json.dumps(state, indent=2))
        return
    # Linux lock prevents timer/manual overlap, including during migration.
    import fcntl
    state_dir = Path(config['state_dir'])
    state_dir.mkdir(parents=True, exist_ok=True, mode=0o700)
    with (state_dir / 'deploy.lock').open('w') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        deployer = Deployer(config)
        if args.action == 'resume':
            # Operator must resolve failed migration/health and restore Caddy first.
            text = Path(config['caddyfile']).read_text(encoding='utf-8')
            if '# parrotgo-autodeploy-maintenance' in text or not deployer.healthy():
                raise RuntimeError('Repair runtime and restore saved Caddyfile before resume')
            deployer.record('idle')
        else:
            deployer.tick()


if __name__ == '__main__':
    try:
        main()
    except Exception as exc:
        print('Autodeploy failed: ' + str(exc), flush=True)
        raise SystemExit(1)
