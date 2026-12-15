"""Deployment failure paths without Docker, network, providers or production data."""
import importlib.util
import json
from pathlib import Path

import pytest

spec = importlib.util.spec_from_file_location('autodeploy', Path(__file__).parents[1] / 'deploy/autodeploy.py')
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


def test_maintenance_preserves_other_sites_and_rejects_duplicate():
    original = 'parrotgo.me {\n reverse_proxy app:8000\n}\nc4-app-t016.parrotgo.me {\n reverse_proxy parrotgo-backend:8000\n}\n'
    updated = module.maintenance_config(original, 'c4-app-t016.parrotgo.me')
    assert updated.startswith('parrotgo.me {\n reverse_proxy app:8000\n}')
    assert updated.count('respond @parrotgo_autodeploy') == 1
    with pytest.raises(ValueError):
        module.maintenance_config(updated, 'c4-app-t016.parrotgo.me')
    with pytest.raises(ValueError):
        module.maintenance_config(original, 'missing.example')


def test_image_update_preserves_secrets_without_duplicate():
    updated = module.update_image('SECRET=private\nPARROTGO_IMAGE=old\nMODE=live\n', 'new')
    assert updated == 'SECRET=private\nPARROTGO_IMAGE=new\nMODE=live\n'
    with pytest.raises(ValueError):
        module.update_image('PARROTGO_IMAGE=a\nPARROTGO_IMAGE=b\n', 'new')


@pytest.fixture
def deployment(tmp_path, monkeypatch):
    root = tmp_path / 'app'
    root.mkdir()
    (root / '.env').write_text('SECRET=preserved\nPARROTGO_IMAGE=old\n')
    caddy = tmp_path / 'Caddyfile'
    caddy.write_text('c4-app-t016.parrotgo.me {\n reverse_proxy parrotgo-backend:8000\n}\n')
    config = dict(deploy_dir=str(root), state_dir=str(tmp_path / 'state'),
                  caddyfile=str(caddy), caddy_container='caddy',
                  customer_host='c4-app-t016.parrotgo.me',
                  release_tag='ghcr.io/nvuoc/parrotgo:deploy-main', drain_timeout=0)
    d = module.Deployer(config)
    image = 'ghcr.io/nvuoc/parrotgo@sha256:' + 'a' * 64
    calls = []

    def fake_run(args, **kwargs):
        calls.append(args)
        if args[:3] == ['docker', 'image', 'inspect']:
            return json.dumps([{'RepoDigests': [image]}])
        if args[0] == 'curl':
            return '503'
        if args[:4] == ['docker', 'exec', 'caddy', 'cat']:
            return caddy.read_text().strip()
        return ''

    monkeypatch.setattr(module, 'run', fake_run)
    monkeypatch.setattr(module.time, 'sleep', lambda _: None)
    monkeypatch.setattr(d, 'healthy', lambda: True)
    monkeypatch.setattr(d, 'active_leases', lambda: 0)
    monkeypatch.setattr(d, 'inspect', lambda _: {'State': {'Running': False}})
    commands = []

    def compose(*args):
        commands.append(args)
        return ''

    monkeypatch.setattr(d, 'compose', compose)
    return d, image, commands, calls


def test_success_backup_before_start_and_pin_digest(deployment):
    d, image, commands, _ = deployment
    before = Path(d.config['caddyfile']).read_text()
    d.tick()
    assert d.state['phase'] == 'ready'
    assert d.state['image'] == image
    migration = next(i for i, cmd in enumerate(commands) if 'src.cli.dashboard' in cmd)
    verify = next(i for i, cmd in enumerate(commands) if 'verify-backup' in cmd)
    start = next(i for i, cmd in enumerate(commands) if cmd[0] == 'up')
    stop = next(i for i, cmd in enumerate(commands) if cmd[0] == 'stop')
    assert stop < migration < verify < start
    assert Path(d.config['caddyfile']).read_text() == before
    assert 'SECRET=preserved' in (d.root / '.env').read_text()
    assert image in (d.root / '.env').read_text()
    commands.clear()
    d.tick()
    assert not commands  # Already deployed digest cannot restart writers.


def test_active_call_timeout_restores_site_without_stopping(deployment, monkeypatch):
    d, _, commands, _ = deployment
    before = Path(d.config['caddyfile']).read_text()
    monkeypatch.setattr(d, 'active_leases', lambda: 1)
    d.tick()
    assert d.state['phase'] == 'deferred'
    assert not any(cmd[0] in ('stop', 'up') for cmd in commands)
    assert Path(d.config['caddyfile']).read_text() == before


@pytest.mark.parametrize('failure', ['src.cli.dashboard', 'verify-backup', 'up'])
def test_failure_keeps_maintenance_and_blocks_retry(deployment, monkeypatch, failure):
    d, _, commands, _ = deployment
    original_compose = d.compose

    def compose(*args):
        if failure in args:
            raise RuntimeError('simulated failure')
        return original_compose(*args)

    monkeypatch.setattr(d, 'compose', compose)
    with pytest.raises(RuntimeError):
        d.tick()
    assert d.state['phase'] == 'blocked'
    assert '# parrotgo-autodeploy-maintenance' in Path(d.config['caddyfile']).read_text()
    assert (d.root / '.env').read_text().endswith('PARROTGO_IMAGE=old\n')
    commands.clear()
    with pytest.raises(RuntimeError, match='blocked/interrupted'):
        d.tick()
    assert not commands


def test_invalid_edge_never_stops_writers(deployment, monkeypatch):
    d, _, commands, _ = deployment
    previous = module.run
    monkeypatch.setattr(module, 'run', lambda args, **kwargs: '422' if args[0] == 'curl' else previous(args, **kwargs))
    with pytest.raises(RuntimeError, match='public edge'):
        d.tick()
    assert d.state['phase'] == 'blocked'
    assert not any(cmd[0] == 'stop' for cmd in commands)


def test_interrupted_deployment_never_restarts_itself(deployment):
    d, _, commands, _ = deployment
    d.record('migrating')
    with pytest.raises(RuntimeError, match='blocked/interrupted'):
        d.tick()
    assert not commands


def test_unhealthy_release_stays_in_maintenance(deployment, monkeypatch):
    d, _, commands, _ = deployment
    d.config['health_timeout'] = 0
    checks = iter([True, False])
    monkeypatch.setattr(d, 'healthy', lambda: next(checks))
    with pytest.raises(RuntimeError, match='health checks'):
        d.tick()
    assert d.state['phase'] == 'blocked'
    assert '# parrotgo-autodeploy-maintenance' in Path(d.config['caddyfile']).read_text()
    assert any(cmd[0] == 'up' for cmd in commands)


def test_writer_still_running_prevents_migration(deployment, monkeypatch):
    d, _, commands, _ = deployment
    monkeypatch.setattr(d, 'inspect', lambda _: {'State': {'Running': True}})
    with pytest.raises(RuntimeError, match='Writer did not stop'):
        d.tick()
    assert not any('src.cli.dashboard' in cmd for cmd in commands)
    assert d.state['phase'] == 'blocked'


def test_stale_caddy_mount_fails_before_maintenance(deployment, monkeypatch):
    d, _, commands, _ = deployment
    previous = module.run
    monkeypatch.setattr(module, 'run', lambda args, **kwargs: 'stale file' if 'cat' in args else previous(args, **kwargs))
    before = Path(d.config['caddyfile']).read_text()
    with pytest.raises(ValueError, match='mount is stale'):
        d.tick()
    assert Path(d.config['caddyfile']).read_text() == before
    assert not any(cmd[0] == 'stop' for cmd in commands)


def test_status_reads_snapshot_without_lock_or_docker(tmp_path, monkeypatch, capsys):
    import sys
    state_dir = tmp_path / 'state'
    state_dir.mkdir()
    module.save(state_dir / 'state.json', {'phase': 'migrating', 'target': 'test-digest'})
    config = tmp_path / 'config.json'
    config.write_text(json.dumps({'state_dir': str(state_dir)}))
    # fcntl cannot be imported in this test; status must return before locking.
    monkeypatch.setitem(sys.modules, 'fcntl', None)
    monkeypatch.setattr(sys, 'argv', ['autodeploy', '--config', str(config), 'status'])
    module.main()
    assert json.loads(capsys.readouterr().out) == {'phase': 'migrating', 'target': 'test-digest'}


def test_status_before_first_deploy_does_not_create_state(tmp_path, monkeypatch, capsys):
    import sys
    config = tmp_path / 'config.json'
    state_dir = tmp_path / 'missing-state'
    config.write_text(json.dumps({'state_dir': str(state_dir)}))
    monkeypatch.setattr(sys, 'argv', ['autodeploy', '--config', str(config), 'status'])
    module.main()
    assert json.loads(capsys.readouterr().out) == {}
    assert not state_dir.exists()
