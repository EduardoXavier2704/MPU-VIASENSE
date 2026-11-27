"""Upload explícito de evidência ao Firebase Storage, somente após configuração."""
import argparse
import hashlib
import os
from pathlib import Path


def upload(path):
    if os.getenv('VIASENSE_ENABLE_FIREBASE')!='true': raise ValueError('Firebase não ativado explicitamente')
    path=Path(path).resolve()
    if not path.is_file() or path.suffix.lower() not in ('.mp4','.jpg','.png'):
        raise ValueError('Evidência deve ser arquivo MP4/JPG/PNG')
    with path.open('rb') as stream:digest=hashlib.file_digest(stream,'sha256').hexdigest()
    import firebase_admin
    from firebase_admin import storage
    from google.api_core.exceptions import PreconditionFailed
    app=firebase_admin.initialize_app(options={'projectId':os.environ['FIREBASE_PROJECT_ID'],
                'storageBucket':os.environ['FIREBASE_STORAGE_BUCKET']},name='evidence-'+digest[:12])
    key='evidence_v1/'+digest+path.suffix.lower()
    blob=storage.bucket(app=app).blob(key);blob.metadata={'sha256':digest}
    try:blob.upload_from_filename(str(path),if_generation_match=0)
    except PreconditionFailed:
        blob.reload()
        if blob.metadata.get('sha256')!=digest:raise ValueError('Objeto existente diverge do hash')
    return key


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('file',type=Path)
    args=parser.parse_args();print(upload(args.file))
