"""Pacote instalável só após execução real, métricas de teste e revisão explícita."""
import json
import math
from pathlib import Path
import shutil
from .audit_training import audit,digest
from .publish_checkpoint import publish


def export(run,data_yaml,test_metrics,output,*,reviewed=False):
    if not reviewed:raise ValueError('Aprovar a avaliação antes de exportar como candidato instalável.')
    run,data_yaml,test_metrics,output=map(Path,(run,data_yaml,test_metrics,output))
    audit_report=audit(data_yaml)
    metrics=json.loads(test_metrics.read_text(encoding='utf-8'))
    if (metrics.get('split')!='test' or metrics.get('dataset_version')!=audit_report['dataset_version']
            or set(metrics.get('per_class',{}))!={'buraco','rachadura_longitudinal','rachadura_transversal'}):
        raise ValueError('Métricas não correspondem ao teste reservado e às três classes.')
    if output.exists():raise FileExistsError('Destino de exportação já existe.')
    if not (run/'weights/best.pt').is_file():raise FileNotFoundError('best.pt real ausente.')
    if metrics.get('model_sha256')!=digest(run/'weights/best.pt'):
        raise ValueError('Métricas não pertencem ao checkpoint selecionado.')
    for row in metrics['per_class'].values():
        for key in ('precision','recall','mAP50','mAP50_95'):
            value=row.get(key)
            if type(value) not in (int,float) or not math.isfinite(value) or not 0<=value<=1:
                raise ValueError('Métrica ausente ou inválida.')
    output.mkdir(parents=True)
    publish(run,data_yaml.resolve().parent/'preparation.json',output/'modelos/viasense.pt')
    (output/'metrics').mkdir()
    shutil.copy2(test_metrics,output/'metrics/test_metrics.json')
    for name in ('results.csv','args.yaml','results.png','confusion_matrix.png'):
        if (run/name).is_file():shutil.copy2(run/name,output/name)
    shutil.copy2(run/'weights/best.pt',output/'best.pt')
    shutil.copy2(data_yaml.resolve().parent/'preparation.json',output/'preparation.json')
    (output/'audit.json').write_text(json.dumps(audit_report,indent=2),encoding='utf-8')
    (output/'INSTALAR.txt').write_text(
        'Candidato treinado: revisar métricas e erros antes de usar em produção.\n'
        'Copiar modelos/viasense.pt e modelos/viasense.json para inteligencia_artificial/modelos/.\n'
        'Não sobrescrever pesos existentes sem preservar a versão anterior.\n'
        'Executar validate_artifact e o detector em imagens independentes antes do vídeo.\n'
        'As métricas estão em metrics/test_metrics.json; não representam validação operacional em ônibus.\n',encoding='utf-8')
    return Path(shutil.make_archive(str(output),'zip',root_dir=output))
