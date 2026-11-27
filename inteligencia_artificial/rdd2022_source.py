"""Fonte oficial Figshare. Download grande é opt-in; não extrai nem treina."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import shutil
import urllib.request

METADATA_URL='https://api.figshare.com/v2/articles/21431547'
ARCHIVE_NAME='RDD2022_released_through_CRDDC2022.zip'


def metadata():
    with urllib.request.urlopen(METADATA_URL,timeout=45) as response:
        article=json.load(response)
    archive=next(f for f in article['files'] if f['name']==ARCHIVE_NAME)
    if not re.fullmatch(r'https://ndownloader.figshare.com/files/\d+',archive['download_url']):
        raise ValueError('Endereço de distribuição inesperado.')
    if not re.fullmatch('[a-f0-9]{32}',archive['computed_md5']):
        raise ValueError('Checksum oficial ausente.')
    return {'metadata_url':METADATA_URL,'doi':article['doi'],'license':article['license'],
            'archive':{k:archive[k] for k in ('name','size','download_url','computed_md5')},
            'license_note':'Conferir divergência CC BY no Figshare / CC BY-SA no repositório antes de redistribuir.'}


def download(info,directory):
    directory=Path(directory);directory.mkdir(parents=True,exist_ok=True)
    archive=info['archive'];target=directory/archive['name'];partial=target.with_suffix('.zip.part')
    if target.exists() or partial.exists():raise FileExistsError('Arquivo/parte já existe; não sobrescrever.')
    if shutil.disk_usage(directory).free<archive['size']*3:
        raise ValueError('Espaço insuficiente: reservar ao menos 3x o ZIP para preparação; recomenda-se 50 GiB livres.')
    md5=hashlib.md5();sha=hashlib.sha256();size=0
    with urllib.request.urlopen(archive['download_url'],timeout=120) as response,partial.open('xb') as output:
        while chunk:=response.read(4*1024*1024):
            output.write(chunk);md5.update(chunk);sha.update(chunk);size+=len(chunk)
    if size!=archive['size'] or md5.hexdigest()!=archive['computed_md5']:
        raise ValueError('Tamanho/checksum incorreto; parte preservada para diagnóstico, não usar.')
    partial.rename(target)
    provenance={**info,'downloaded_bytes':size,'sha256':sha.hexdigest()}
    target.with_suffix('.source.json').write_text(json.dumps(provenance,indent=2),encoding='utf-8')
    return target


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--download',type=Path,help='Baixar ZIP completo explicitamente neste diretório.')
    args=parser.parse_args();info=metadata()
    if args.download:print(download(info,args.download))
    else:print(json.dumps(info,indent=2,ensure_ascii=False))
