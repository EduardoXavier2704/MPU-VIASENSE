"""Inicia o ViaSense com configuração local; nunca imprime credenciais."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parent


def environment(mode):
    env = dict(os.environ)
    env['VIASENSE_MODE'] = mode
    if mode == 'production':
        admin = ROOT / 'credenciais' / 'firebase-admin.json'
        web = ROOT / 'credenciais' / 'firebase-web-config.json'
        if not admin.is_file() or not web.is_file():
            raise ValueError('Salvar firebase-admin.json e firebase-web-config.json na pasta credenciais.')
        account = json.loads(admin.read_text(encoding='utf-8-sig'))
        config = json.loads(web.read_text(encoding='utf-8-sig'))
        if account.get('project_id') != 'mpu-viasense' or config.get('projectId') != 'mpu-viasense':
            raise ValueError('As duas configurações devem pertencer a mpu-viasense.')
        if account.get('type') != 'service_account' or not account.get('private_key'):
            raise ValueError('Credencial administrativa inválida.')
        if not isinstance(config.get('apiKey'), str) or not config['apiKey'].strip():
            raise ValueError('apiKey Web ausente.')
        env.update(VIASENSE_ENABLE_FIREBASE='true', FIREBASE_PROJECT_ID='mpu-viasense',
                   FIREBASE_WEB_API_KEY=config['apiKey'], GOOGLE_APPLICATION_CREDENTIALS=str(admin))
        if config.get('storageBucket'):
            env['FIREBASE_STORAGE_BUCKET'] = config['storageBucket']
    else:
        env['VIASENSE_ENABLE_FIREBASE'] = 'false'
    return env


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--mode', choices=('demo', 'production'), default='demo')
    args = parser.parse_args()
    try:
        env = environment(args.mode)
    except (OSError, ValueError) as exc:
        parser.exit(2, f'Configuração incompleta: {exc}\n')
    print(f'ViaSense modo {args.mode}: http://127.0.0.1:8000', flush=True)
    try:
        return subprocess.call([sys.executable, '-m', 'uvicorn', 'backend.main:app',
                                '--host', '127.0.0.1', '--port', '8000'], cwd=ROOT, env=env)
    except KeyboardInterrupt:
        return 130


if __name__ == '__main__':
    sys.exit(main())
