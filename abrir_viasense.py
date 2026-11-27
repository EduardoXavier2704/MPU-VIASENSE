"""Abre o sistema local sem exigir VS Code ou comandos manuais."""
import argparse
import json
from pathlib import Path
import socket
import subprocess
import sys
import time
import urllib.request
import webbrowser
from iniciar_servidor import environment

ROOT = Path(__file__).resolve().parent
URL = 'http://127.0.0.1:8000'


def ready():
    try:
        with urllib.request.urlopen(URL + '/api/v1/config', timeout=2) as response:
            config = json.load(response)
        with urllib.request.urlopen(URL + '/openapi.json', timeout=2) as response:
            schema = json.load(response)
        return (schema.get('info', {}).get('title') == 'ViaSense'
                and config.get('mode') == 'production')
    except (OSError, ValueError):
        return False


def start():
    env = environment('production')
    if ready():
        return
    with socket.socket() as connection:
        connection.settimeout(1)
        if connection.connect_ex(('127.0.0.1', 8000)) == 0:
            raise RuntimeError('A porta 8000 está ocupada por outro serviço ou modo. Não encerrei esse serviço.')
    log = ROOT / 'resultados' / 'servidor.log'
    log.parent.mkdir(exist_ok=True)
    with log.open('a', encoding='utf-8') as output:
        process = subprocess.Popen(
            [sys.executable, '-m', 'uvicorn', 'backend.main:app', '--host', '127.0.0.1', '--port', '8000'],
            cwd=ROOT, env=env, stdout=output, stderr=subprocess.STDOUT,
            stdin=subprocess.DEVNULL,
            creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
    deadline = time.monotonic() + 60
    while time.monotonic() < deadline:
        if ready():
            return
        if process.poll() is not None:
            raise RuntimeError(f'O servidor não iniciou. Consulte {log}')
        time.sleep(0.5)
    process.terminate()
    raise RuntimeError(f'O servidor demorou a iniciar. Consulte {log}')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--no-browser', action='store_true')
    args = parser.parse_args()
    try:
        start()
        if not args.no_browser:
            webbrowser.open(URL)
        print('ViaSense disponível em ' + URL)
        return 0
    except (OSError, ValueError, RuntimeError) as exc:
        print('Não foi possível abrir o ViaSense: ' + str(exc))
        return 1


if __name__ == '__main__':
    sys.exit(main())
