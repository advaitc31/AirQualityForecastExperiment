"""Read submitted DOCX files without publishing manuscript text or author metadata."""
from pathlib import Path
import argparse, hashlib, json, zipfile
from xml.etree import ElementTree as ET
NS={'w':'http://schemas.openxmlformats.org/wordprocessingml/2006/main'}

def inspect(path):
    with zipfile.ZipFile(path) as z:
        root=ET.fromstring(z.read('word/document.xml'))
        body=root.find('w:body',NS)
        paragraphs=[''.join(t.text or '' for t in p.findall('.//w:t',NS)) for p in body.findall('w:p',NS)]
        start=paragraphs.index('Abstract')
        tables=[[[ ''.join(t.text or '' for t in c.findall('.//w:t',NS)) for c in row.findall('w:tc',NS)] for row in table.findall('w:tr',NS)] for table in body.findall('w:tbl',NS)]
        digest=lambda value:hashlib.sha256(json.dumps(value,ensure_ascii=False).encode()).hexdigest()
        return dict(filename=path.name,sha256=hashlib.sha256(path.read_bytes()).hexdigest(),tables=len(tables),
                    drawings=len(root.findall('.//w:drawing',NS)),media_files=sum(n.startswith('word/media/') for n in z.namelist()),
                    body_from_abstract_sha256=digest(paragraphs[start:]),table_content_sha256=digest(tables))

def main():
    p=argparse.ArgumentParser();p.add_argument('files',nargs='+',type=Path);p.add_argument('--output',type=Path,required=True);a=p.parse_args()
    rows=[inspect(f) for f in a.files]
    report=dict(manuscripts=rows,identical_tables=len({r['table_content_sha256'] for r in rows})==1,
      identical_body_from_abstract=len({r['body_from_abstract_sha256'] for r in rows})==1,
      six_table_two_figure_version_present=any(r['tables']==6 and r['drawings']==2 for r in rows))
    a.output.write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report,indent=2))

if __name__=='__main__':main()
