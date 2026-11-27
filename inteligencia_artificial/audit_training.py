"""Auditoria verificável do dataset preparado antes de iniciar YOLO."""
from collections import Counter
import hashlib
import json
import math
from pathlib import Path
import cv2
import numpy as np
import yaml
from .config import CLASSES


def digest(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream,'sha256').hexdigest()


def audit(data_yaml):
    data_yaml=Path(data_yaml).resolve()
    data=yaml.safe_load(data_yaml.read_text(encoding='utf-8'))
    if data.get('names')!=dict(enumerate(CLASSES)):
        raise ValueError('Classes do dataset incompatíveis.')
    root=Path(data.get('path',data_yaml.parent))
    if not root.is_absolute():root=data_yaml.parent/root
    root=root.resolve()
    preparation=json.loads((root/'preparation.json').read_text(encoding='utf-8'))
    inventory=preparation.get('inventory',[])
    version=hashlib.sha256(json.dumps(inventory,sort_keys=True).encode()).hexdigest()
    if not inventory or version!=preparation.get('dataset_version'):
        raise ValueError('Inventário ou versão de preparação inválidos.')
    expected={}
    groups={}
    for row in inventory:
        split=row['split'];name=Path(row['image'].replace('\\','/')).name
        key=(split,name)
        if key in expected:raise ValueError('Inventário repete imagem.')
        if row['group_id'] in groups and groups[row['group_id']]!=split:
            raise ValueError('Grupo de sequência atravessa splits.')
        groups[row['group_id']]=split
        expected[key]=row
    hashes=set();seen=set();report={}
    for split in ('train','val','test'):
        image_dir=(root/data[split]).resolve()
        label_dir=root/'labels'/split
        if not image_dir.is_relative_to(root) or not image_dir.is_dir() or not label_dir.is_dir():
            raise ValueError('Diretórios de dados inválidos.')
        images=sorted(p for p in image_dir.iterdir() if p.is_file() and p.suffix.lower() in ('.jpg','.jpeg','.png'))
        if not images:raise ValueError(f'Split vazio: {split}')
        labels=set(label_dir.glob('*.txt'));counts=Counter();negatives=0
        for image in images:
            key=(split,image.name);row=expected.get(key)
            if row is None:raise ValueError('Imagem não consta na proveniência.')
            seen.add(key)
            sha=digest(image)
            if sha!=row['image_sha256'] or sha in hashes:raise ValueError('Imagem alterada ou duplicada.')
            hashes.add(sha)
            frame=cv2.imdecode(np.fromfile(image,dtype=np.uint8),cv2.IMREAD_COLOR)
            if frame is None:raise ValueError('Imagem ilegível.')
            label=label_dir/(image.stem+'.txt')
            if not label.is_file() or digest(label)!=row.get('label_sha256'):
                raise ValueError('Label ausente/alterado; regenerar preparação com hashes de labels.')
            labels.discard(label)
            lines=label.read_text(encoding='utf-8').splitlines()
            if not lines:
                if row.get('negative_reviewed')!='true':raise ValueError('Negativo sem revisão registrada.')
                negatives+=1
            for line in lines:
                values=line.split()
                if len(values)!=5:raise ValueError('Label YOLO deve conter cinco campos.')
                cls,cx,cy,w,h=map(float,values)
                if not all(math.isfinite(v) for v in (cls,cx,cy,w,h)) or cls not in (0,1,2):
                    raise ValueError('Classe/números inválidos.')
                if not (0<w<=1 and 0<h<=1 and cx-w/2>=-1e-7 and cy-h/2>=-1e-7
                        and cx+w/2<=1+1e-7 and cy+h/2<=1+1e-7):
                    raise ValueError('Caixa normalizada fora da imagem.')
                counts[CLASSES[int(cls)]]+=1
        if labels:raise ValueError('Labels órfãos.')
        if any(counts[name]==0 for name in CLASSES):raise ValueError('Split sem as três classes.')
        if dict(counts)!=preparation['counts'][split]:raise ValueError('Contagens divergem da preparação.')
        report[split]={'images':len(images),'negatives':negatives,'objects':dict(counts)}
    if seen!=set(expected):raise ValueError('Inventário não corresponde aos arquivos materializados.')
    return {'dataset_version':version,'splits':report,'exact_duplicates':0,
            'human_review_pending':'confirmar origem dos grupos e quase duplicatas visualmente'}


if __name__=='__main__':
    import argparse
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('data',type=Path)
    print(json.dumps(audit(parser.parse_args().data),ensure_ascii=False,indent=2))
