import json
from pathlib import Path
import tempfile
import unittest

import cv2
import numpy as np
from fastapi.testclient import TestClient

from .local_evidence import occurrence_image
from .main import create_app


class LocalEvidenceTests(unittest.TestCase):
    def test_authentication_required(self):
        response=TestClient(create_app('demo')).get('/api/v1/occurrences/test/image')
        self.assertEqual(response.status_code,401)

    def test_real_frame_and_reject_external_path_and_unrelated_observation(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory);(root/'videos').mkdir()
            output=root/'resultados/video_example';output.mkdir(parents=True)
            video=root/'videos/input.mp4'
            writer=cv2.VideoWriter(str(video),cv2.VideoWriter_fourcc(*'mp4v'),10,(64,48))
            self.assertTrue(writer.isOpened())
            writer.write(np.full((48,64,3),150,dtype=np.uint8));writer.release()
            observation={'detection_id':'run:0','frame_index':0,'bbox_xyxy':[4,5,25,30],
                         'damage_type':'buraco','confidence':0.5}
            record={'video_id':'video','model_sha256':'sha','observations':[observation]}
            report={'source_video':{'id':'video','path':str(video),'size_bytes':video.stat().st_size,
                                   'height':48,'width':64},'model':{'sha256':'sha'},
                    'summary':{'status':'completed'},'detections':[dict(observation)]}
            path=output/'deteccoes.json';path.write_text(json.dumps(report))
            encoded=occurrence_image(record,root)
            image=cv2.imdecode(np.frombuffer(encoded,dtype=np.uint8),cv2.IMREAD_COLOR)
            self.assertEqual(image.shape,(48,64,3))
            record['observations'][0]['bbox_xyxy']=(4,5,25,30)
            self.assertTrue(occurrence_image(record,root))
            record['observations'][0]['bbox_xyxy']=[1,2,3,4]
            with self.assertRaises(FileNotFoundError):occurrence_image(record,root)
            record['observations'][0]['bbox_xyxy']=[4,5,25,30]
            report['source_video']['path']=str(root/'outside.mp4')
            path.write_text(json.dumps(report))
            with self.assertRaises(FileNotFoundError):occurrence_image(record,root)


if __name__=='__main__': unittest.main()
