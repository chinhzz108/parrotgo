"""Prepare an allowlisted source overlay; never archive runtime/customer data."""
import argparse
import hashlib
import io
import json
from pathlib import Path
import tarfile
import subprocess

ROOT=Path(__file__).resolve().parents[1]


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--output',type=Path,required=True)
    parser.add_argument('--base-image',required=True)
    parser.add_argument('--minimal',action='store_true')
    args=parser.parse_args()
    files=[]
    directories=['src','tests','scripts','deploy','.github/workflows','data/seed_data']
    if args.minimal:
        directories=['src/addressbridge/resources','src/testing/robustness']
        changed=subprocess.check_output(['git','diff','--name-only'],cwd=ROOT,text=True).splitlines()
        files += [ROOT/p for p in changed if p.startswith('src/') and p.endswith('.py')]
        files += [ROOT/p for p in ['src/addressbridge/resources_data.py','src/addressbridge/parrotgo_doc_sai_ten.xlsx',
                                  'src/services/addressbridge_runtime.py','src/services/address_progress.py',
                                  'src/services/map_budget.py','src/services/reply_polarity.py',
                                  'tests/test_robustness_tool.py','tests/test_addressbridge_booking.py',
                                  'scripts/build_addressbridge_catalog.py']]
    for name in directories:
        for path in (ROOT/name).rglob('*'):
            if path.is_file() and '__pycache__' not in path.parts and path.suffix.lower() in {'.py','.json','.jsonl','.csv','.txt','.html','.js','.cjs','.css','.svg','.png','.ico','.jpg','.yml','.yaml','.sh','.xlsx'}:
                files.append(path)
    if not args.minimal:
        files += [ROOT/p for p in ['pyproject.toml','requirements.txt','README.md','AGENTS.md','rag.md','docs/changes/TEMPLATE.md']]
    manifest={}
    args.output.parent.mkdir(parents=True,exist_ok=True)
    with tarfile.open(args.output,'x:gz') as archive:
        for path in sorted(set(files)):
            relative=path.relative_to(ROOT).as_posix()
            if any(p.startswith('.env') for p in path.parts): raise ValueError('Secret path refused')
            data=path.read_bytes()
            if path.suffix.lower() in {'.py','.sh'}:
                data=data.replace(b'\r\n',b'\n')
            manifest[relative]=hashlib.sha256(data).hexdigest()
            info=tarfile.TarInfo(relative); info.size=len(data); info.mode=0o644
            archive.addfile(info,io.BytesIO(data))
        extra={'Dockerfile.overlay':f'FROM {args.base_image}\nCOPY . /app\n',
               'release-manifest.json':json.dumps(manifest,sort_keys=True,indent=2)}
        for name,text in extra.items():
            data=text.encode();info=tarfile.TarInfo(name);info.size=len(data);info.mode=0o644
            archive.addfile(info,io.BytesIO(data))
    from dotenv import dotenv_values
    secrets=[v.encode() for k,v in dotenv_values(ROOT/'.env').items() if v and len(v)>12 and any(s in k for s in ('API_KEY','SECRET','TOKEN'))]
    with tarfile.open(args.output) as archive:
        credential_hits=[m.name for m in archive.getmembers() if m.isfile() and any(s in archive.extractfile(m).read() for s in secrets)]
    if credential_hits: raise ValueError('Refusing release: credential content detected in '+','.join(credential_hits))
    inventory=args.output.with_suffix('.inventory.json')
    inventory.write_text(json.dumps({'files':manifest,'credential_hits':credential_hits},ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps({'archive':str(args.output),'files':len(manifest),'inventory':str(inventory),
                      'credential_hits':credential_hits,'sha256':hashlib.sha256(args.output.read_bytes()).hexdigest()}))


if __name__=='__main__':main()
