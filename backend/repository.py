"""Firestore em produção; memória exclusivamente em demonstração/teste."""
from copy import deepcopy
from threading import RLock
from .domain import apply_review, apply_location


class DemoRepository:
    def locate(self,key,update,actor):
        with self.lock:
            if key not in self.records:raise KeyError(key)
            self.records[key]=apply_location(self.records[key],update,actor)
            return deepcopy(self.records[key])
    def __init__(self): self.records={}; self.imports={}; self.lock=RLock()
    def list(self):
        with self.lock: return deepcopy(list(self.records.values()))
    def get(self,key):
        with self.lock: return deepcopy(self.records.get(key))
    def ingest(self,key,digest,records,payload,actor):
        with self.lock:
            old=self.imports.get(key)
            if old and old!=digest: raise ValueError('import_conflict')
            if not old:
                self.records.update({r['id']:deepcopy(r) for r in records}); self.imports[key]=digest
            return [r['id'] for r in records]
    def review(self,key,review,actor):
        with self.lock:
            if key not in self.records: raise KeyError(key)
            self.records[key]=apply_review(self.records[key],review,actor)
            return deepcopy(self.records[key])


class FirebaseRepository:
    def locate(self,key,update,actor):
        ref=self.db.collection(self.occurrences).document(key)
        @self.fs.transactional
        def write(tx):
            snap=ref.get(transaction=tx)
            if not snap.exists:raise KeyError(key)
            updated=apply_location(snap.to_dict(),update,actor);tx.set(ref,updated);return updated
        return write(self.db.transaction())
    def __init__(self,app,namespace=''):
        import re
        if namespace not in ('','test_') and not re.fullmatch(r'user_[a-f0-9]{64}_(test_)?',namespace): raise ValueError('Namespace inválido')
        from firebase_admin import firestore
        self.fs=firestore; self.db=firestore.client(app)
        self.occurrences=namespace+'occurrences_v1'; self.videos=namespace+'videos_v1'
    def list(self): return [d.to_dict() for d in self.db.collection(self.occurrences).limit(500).stream()]
    def get(self,key): return self.db.collection(self.occurrences).document(key).get().to_dict()
    def ingest(self,key,digest,records,payload,actor):
        if len(records)>400: raise ValueError('Dividir importação: limite transacional 400 ocorrências')
        ref=self.db.collection(self.videos).document(key)
        @self.fs.transactional
        def write(tx):
            old=ref.get(transaction=tx)
            if old.exists:
                if old.to_dict()['digest']!=digest: raise ValueError('import_conflict')
                return [r['id'] for r in records]
            tx.set(ref,{'digest':digest,'payload':payload,'actor':actor})
            for record in records: tx.create(self.db.collection(self.occurrences).document(record['id']),record)
            return [r['id'] for r in records]
        return write(self.db.transaction())
    def review(self,key,review,actor):
        ref=self.db.collection(self.occurrences).document(key)
        @self.fs.transactional
        def write(tx):
            snap=ref.get(transaction=tx)
            if not snap.exists: raise KeyError(key)
            updated=apply_review(snap.to_dict(),review,actor); tx.set(ref,updated); return updated
        return write(self.db.transaction())
