"""Testes de preparação/auditoria com imagens artificiais, sem treinamento."""
import csv
import json
from pathlib import Path
import tempfile
import unittest
import cv2
import numpy as np
from .prepare_training import prepare
from .audit_training import audit


class AuditTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup)
        self.root=Path(self.temp.name);self.raw=self.root/'raw';self.raw.mkdir();self.out=self.root/'out'
        rows=[]
        for i,split in enumerate(('train','val','test')):
            cv2.imwrite(str(self.raw/f'{i}.png'),np.full((32,64,3),20+i*30,np.uint8))
            objects=''.join(f'<object><name>{c}</name><bndbox><xmin>1</xmin><ymin>1</ymin><xmax>32</xmax><ymax>16</ymax></bndbox></object>' for c in ('D40','D00','D10'))
            (self.raw/f'{i}.xml').write_text('<annotation><size><width>64</width><height>32</height></size>'+objects+'</annotation>')
            rows.append({'image':f'{i}.png','annotation':f'{i}.xml','group_id':str(i),'split':split})
        self.manifest=self.root/'inventory.csv'
        with self.manifest.open('w',newline='') as stream:
            writer=csv.DictWriter(stream,fieldnames=['image','annotation','group_id','split']);writer.writeheader();writer.writerows(rows)
    def ready(self):prepare(self.manifest,self.raw,self.out,1);return self.out/'data.yaml'
    def test_preparation_audit_three_classes_each_split(self):
        report=audit(self.ready())
        self.assertEqual(report['exact_duplicates'],0)
        for split in ('train','val','test'):
            self.assertEqual(report['splits'][split]['images'],1)
            self.assertEqual(set(report['splits'][split]['objects']),{'buraco','rachadura_longitudinal','rachadura_transversal'})
    def test_modified_label_rejected(self):
        data=self.ready();label=self.out/'labels/train/0.txt';label.write_text(label.read_text()+'\n')
        with self.assertRaises(ValueError):audit(data)
    def test_modified_image_rejected(self):
        data=self.ready();cv2.imwrite(str(self.out/'images/val/1.png'),np.zeros((32,64,3),np.uint8))
        with self.assertRaises(ValueError):audit(data)
    def test_group_crossing_refused_before_materialization(self):
        text=self.manifest.read_text().replace('1.png,1.xml,1,val','1.png,1.xml,0,val')
        self.manifest.write_text(text)
        with self.assertRaises(ValueError):prepare(self.manifest,self.raw,self.out,1)
        self.assertFalse(self.out.exists())
    def test_no_overwrite(self):
        self.ready()
        with self.assertRaises(FileExistsError):prepare(self.manifest,self.raw,self.out,1)
    def test_orphan_label_rejected(self):
        data=self.ready();(self.out/'labels/test/orphan.txt').write_text('')
        with self.assertRaises(ValueError):audit(data)


if __name__=='__main__':unittest.main()
