"""Instala apenas os artefatos demonstrativos, sem credenciais ou escrita no Firebase."""
import hashlib
import json
from pathlib import Path
import shutil

source=Path(__file__).resolve().parent
root=source.parent
report=json.loads((source/'deteccoes.json').read_text(encoding='utf-8'))
manifest=json.loads((source/'viasense.json').read_text(encoding='utf-8'))
assert hashlib.sha256((source/'viasense.pt').read_bytes()).hexdigest()==manifest['sha256']
assert (source/'video_entrada.mp4').stat().st_size==report['source_video']['size_bytes']
targets={
    'video_entrada.mp4':root/'videos'/report['source_video']['name'],
    'viasense.pt':root/'inteligencia_artificial/modelos/viasense.pt',
    'viasense.json':root/'inteligencia_artificial/modelos/viasense.json',
    'deteccoes.json':root/'resultados/video_demonstracao_recife/deteccoes.json',
    'marcado.mp4':root/'resultados/video_demonstracao_recife/marcado.mp4',
}
for name,target in targets.items():
    if target.exists() and hashlib.sha256(target.read_bytes()).digest()!=hashlib.sha256((source/name).read_bytes()).digest():
        raise FileExistsError(f'Não sobrescrevi arquivo diferente: {target}')
for name,target in targets.items():
    target.parent.mkdir(parents=True,exist_ok=True)
    if not target.exists():shutil.copy2(source/name,target)
    print('Disponível:',target)
print('Preparação concluída. Configure Firebase localmente e siga LEIA-ME.txt.')
