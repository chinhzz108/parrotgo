"""Build reproducible candidate-only resources; no Excel dependency at runtime."""
import argparse, hashlib, json
from pathlib import Path
from xml.etree import ElementTree as ET
from zipfile import ZipFile
ROOT=Path(__file__).resolve().parents[1]
NS={'m':'http://schemas.openxmlformats.org/spreadsheetml/2006/main'}
DATA_FILES=('data/processed/hanoi_old_units.csv','data/processed/hanoi_new_units.csv','data/processed/hanoi_crosswalk.csv','data/processed/hanoi_legal_crosswalk_verified.csv','data/evaluation/legal_evidence_packets.csv','data/raw/official/1656-nq.html.txt','data/addressbridge_source_manifest.json')
def read_places(path):
    with ZipFile(path) as archive:
        strings=[]
        if 'xl/sharedStrings.xml' in archive.namelist():
            strings=[''.join(t.text or '' for t in n.findall('.//m:t',NS)) for n in ET.fromstring(archive.read('xl/sharedStrings.xml')).findall('m:si',NS)]
        for row in ET.fromstring(archive.read('xl/worksheets/sheet1.xml')).findall('m:sheetData/m:row',NS)[1:]:
            values={}
            for cell in row.findall('m:c',NS):
                col=''.join(c for c in cell.attrib['r'] if c.isalpha())
                v=cell.find('m:v',NS)
                values[col]=strings[int(v.text)] if cell.get('t')=='s' and v is not None else ''.join(t.text or '' for t in cell.findall('.//m:t',NS)) if cell.get('t')=='inlineStr' else v.text if v is not None else ''
            if values.get('A','').strip(): yield int(row.attrib['r']),values
def build(source,destination):
    checksum=hashlib.sha256(source.read_bytes()).hexdigest()
    entries=[]
    for row,v in read_places(source):
        name=v['A'].strip()
        identity=name+'|'+v.get('C','').strip()+'|'+str(row)
        entries.append({'id':'poi-'+hashlib.sha256(identity.encode()).hexdigest()[:16],'canonical':name,'aliases':sorted({a.strip() for a in v.get('B','').split(';') if a.strip()}),'address_hint':v.get('C','').strip(),'provinces':['Hà Nội'],'verification_status':'candidate_only','source_file':source.name,'source_row':row,'source_sha256':checksum})
    if len({e['id'] for e in entries})!=len(entries): raise ValueError('Duplicate canonical place identity')
    destination.mkdir(parents=True,exist_ok=True)
    body={'schema_version':1,'catalog_version':checksum,'entries':entries}
    payloads={'speech_places.v1.json':(json.dumps(body,ensure_ascii=False,indent=2)+'\n').encode('utf-8')}
    for relative in DATA_FILES: payloads[relative]=(ROOT/relative).read_bytes()
    manifest={'schema_version':1,'catalog_version':checksum,'files':{}}
    for relative,payload in payloads.items():
        path=destination/relative
        path.parent.mkdir(parents=True,exist_ok=True);path.write_bytes(payload)
        manifest['files'][relative]=hashlib.sha256(payload).hexdigest()
    (destination/'manifest.json').write_text(json.dumps(manifest,indent=2)+'\n',encoding='utf-8')
    return body
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--source',type=Path,default=ROOT/'src/addressbridge/parrotgo_doc_sai_ten.xlsx')
    p.add_argument('--output',type=Path,default=ROOT/'src/addressbridge/resources')
    a=p.parse_args();b=build(a.source,a.output);print('Built',len(b['entries']),'places')
