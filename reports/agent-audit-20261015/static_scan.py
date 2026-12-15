import ast
import json
import re
from pathlib import Path

paths = sorted(Path('src').rglob('*.py'))
files = {str(p).replace('\\', '/'): p.read_text(encoding='utf-8-sig') for p in paths}
nodes = {p: ast.parse(s, filename=p) for p, s in files.items()}
references = {}
for p, tree in nodes.items():
    for n in ast.walk(tree):
        if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Load):
            references.setdefault(n.id, set()).add(p)
        elif isinstance(n, ast.Attribute):
            references.setdefault(n.attr, set()).add(p)
        elif isinstance(n, ast.ImportFrom):
            for name in n.names:
                references.setdefault(name.name, set()).add(p)
imports, definitions = {}, []
for p, tree in nodes.items():
    deps = set()
    for n in ast.walk(tree):
        if isinstance(n, ast.ImportFrom) and n.module and n.module.startswith('src'):
            deps.add(n.module)
            deps.update(n.module + '.' + a.name for a in n.names)
        elif isinstance(n, ast.Import):
            deps.update(a.name for a in n.names if a.name.startswith('src'))
    imports[p] = sorted(deps)
    for n in tree.body:
        if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)) and n.name not in references:
            definitions.append({'path':p, 'line':n.lineno, 'name':n.name, 'decorated':bool(n.decorator_list)})
settings_class = next(n for n in nodes['src/config.py'].body if isinstance(n,ast.ClassDef) and n.name == 'Settings')
unused_settings=[]
for n in settings_class.body:
    if isinstance(n,ast.AnnAssign) and isinstance(n.target,ast.Name):
        name=n.target.id
        refs=[p for p,s in files.items() if p != 'src/config.py' and re.search(r'\b'+name+r'\b',s)]
        if not refs: unused_settings.append({'name':name,'line':n.lineno})
inventory=[{'path':p,'lines':len(s.splitlines()),'functions':sum(isinstance(n,(ast.FunctionDef,ast.AsyncFunctionDef)) for n in ast.walk(nodes[p]))} for p,s in files.items()]
result={'python_files':len(files),'lines':sum(x['lines'] for x in inventory),'inventory':inventory,'unused_top_level_candidates':definitions,'settings_without_literal_reference_outside_config':unused_settings,'imports':imports}
Path('reports/agent-audit-20261015/static-scan.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps({k:v for k,v in result.items() if k not in ('imports','inventory')},ensure_ascii=False,indent=2))
