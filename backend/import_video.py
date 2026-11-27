"""Adapta o JSON real da Etapa 3 ao contrato v1; envia somente por comando explícito."""
import argparse
import json
from pathlib import Path
import os
import httpx
from .domain import ImportVideo


def adapt(payload,provenance,gps):
    from .stage3_import import adapt_report
    return adapt_report(payload,provenance,gps)


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('json',type=Path)
    p.add_argument('--provenance',choices=('demo','real'),required=True)
    p.add_argument('--confirm-constant-fps',action='store_true',required=True)
    p.add_argument('--gps',type=Path);p.add_argument('--api',default='http://127.0.0.1:8000')
    p.add_argument('--send',action='store_true');args=p.parse_args()
    data=adapt(json.loads(args.json.read_text(encoding='utf-8')),args.provenance,
               json.loads(args.gps.read_text(encoding='utf-8')) if args.gps else [])
    if not args.send:print(data.model_dump_json(indent=2));return
    token=os.environ.get('VIASENSE_API_TOKEN')
    if not token:raise ValueError('Token ausente em VIASENSE_API_TOKEN')
    r=httpx.post(args.api.rstrip('/')+'/api/v1/videos/import',json=data.model_dump(mode='json'),
                 headers={'Authorization':'Bearer '+token},timeout=60);r.raise_for_status();print(r.text)


if __name__=='__main__':main()
