# Treinamento YOLO e importação de relatórios da Etapa 3

Atualização de 16/11/2026. A abertura do sistema foi preservada, incluindo
ABRIR_VIASENSE.cmd, iniciar_servidor.py e as configurações locais protegidas.
Não houve treinamento local, commit ou push.

## Estado real dos dados

O RDD2022 continua sem acervo rotulado baixado/materializado nesta máquina.
A fonte oficial foi novamente consultada com sucesso pela API Figshare:
https://api.figshare.com/v2/articles/21431547, DOI 10.6084/m9.figshare.21431547.v1.
Arquivo: RDD2022_released_through_CRDDC2022.zip, 13.264.172.619 bytes,
https://ndownloader.figshare.com/files/38030910, MD5 oficial
b62bd51d2ffcfaa76c60f234f0cc2bb3. Nenhum download integral foi executado agora.

O módulo inteligencia_artificial/rdd2022_source.py consulta os metadados atuais.
Sem argumentos ele não baixa o ZIP. --download é opt-in, exige espaço livre,
verifica tamanho/MD5 da fonte e registra SHA-256. Partes incompletas não são
usadas como dataset válido. Não há URL de espelho sem proveniência.

Persistem as condições documentais divergentes: Figshare informa CC BY 4.0;
o repositório dos autores menciona CC BY-SA 4.0 para imagens. Conferir a versão
escolhida antes de redistribuir derivados, sem presumir licença mais permissiva.

Mapeamento: D40→0 buraco, D00→1 rachadura_longitudinal, D10→2
rachadura_transversal. D20/demais classes não viram fundo: revisar/quarentenar a
imagem. Negativos sem objetos exigem negative_reviewed=true após revisão humana.
O conjunto brasileiro não entra automaticamente no treino das orientações.

## Preparação e auditoria

Reutilizados prepare_training.py, split_dataset.py e publish_checkpoint.py.
O preparador agora registra SHA-256 dos labels materializados, além de imagens
e XML. O hash usa os bytes reais escritos, respeitando CRLF do Windows e LF do
Linux. Versão do dataset acompanha o inventário completo.

audit_training.py confere os hashes, inventário/versão, imagens legíveis, pares
imagem/label, órfãos, negativos revisados, coordenadas, classes, duplicatas
exatas e ausência de grupos cruzando splits. Exige as três classes em cada
conjunto. Preparações antigas sem label_sha256 precisam ser regeneradas.

Ainda dependem de dados reais e revisão: identificação de rota/sessão/sequência,
quase duplicatas, caixas corretas, orientação VOC e balanceamento. A proporção
70/15/15 por grupos é auxiliar, não prova ausência de vazamento nem assegura
proporção idêntica por número de imagens. Não usar nomes de frames individuais
como grupos para contornar a auditoria. O teste oficial sem labels não fornece
métricas locais; reservar teste interno rotulado.

## Executar o Colab

1. Abrir https://colab.research.google.com/ e carregar
   treinamento_externo/ViaSense_Colab.ipynb.
2. Selecionar GPU e conferir recursos/custos da sessão. O notebook verifica GPU
   e memória, mas não foi executado no Colab nesta entrega.
3. Enviar treinamento_externo/viasense_treino_fonte.zip, sem credenciais Firebase.
4. Escolher dataset já preparado/auditado ou habilitar explicitamente download
   oficial. Para ZIP completo, reservar 50 GiB livres para download, extração e
   preparação. A fonte é conferida novamente no momento da execução.
5. Para dados brutos, preencher inventory_reviewed.csv com grupos/splits reais e
   conferir RAW_ROOT e VOC_ORIGIN. Habilitar RUN_PREPARE somente após a revisão.
   Não fornecemos inventário fictício para simular dados auditados.
6. Executar auditoria. Se qualquer hash/par/grupo/classe falhar, corrigir os dados
   e regenerar a preparação, sem desligar verificações para conseguir treinar.
7. Definir os critérios de aceitação antes do teste reservado e marcar a revisão
   dos dados. Começar com RUN_PILOT=True: uma época, 640 pixels e batch 2.
8. Avaliar recursos/perdas do piloto. Só então habilitar treino completo de
   YOLO11n, proposta de 50 épocas e batch ajustável à GPU. Pesos genéricos são
   apenas inicialização de treino, nunca um detector pronto de danos.
9. Escolher modelo/limiares pela validação. Congelar seleção e critérios antes de
   habilitar RUN_FINAL_TEST. O código exige métricas efetivamente avaliadas para
   as três classes e salva precisão, recall, mAP50 e mAP50-95 por classe.
10. Revisar erros/métricas reais e habilitar EXPORT_AFTER_REVIEW. O exportador
   exige histórico, best.pt, hashes de modelo/dataset correspondentes e teste
   reservado. Sem essas condições não há pacote instalável.

Todas as flags de execução pesada começam False. O download, treino, teste e
exportação não foram executados nesta máquina. A validação desta entrega é de
JSON/sintaxe do notebook e testes dos auxiliares, não de execução Colab/GPU.

O pacote futuro inclui best.pt, modelos/viasense.pt, modelos/viasense.json,
test_metrics.json, results.csv, args.yaml, preparation.json, audit.json e guia.
Preservar versões anteriores, copiar o par viasense.pt/viasense.json à pasta
inteligencia_artificial/modelos e executar validate_artifact antes de testar
imagens independentes e vídeo urbano. Não alterar manualmente hash para aceitar
checkpoint diferente. Arquivos de /content no Colab são voláteis: fazer backup.

## Importar diretamente o JSON da Etapa 3 no painel

Não é mais necessário converter o arquivo manualmente. O painel detecta o
relatório original e usa POST /api/v1/videos/import-stage3.

1. Entrar normalmente no ViaSense com usuário reviewer/admin.
2. Para o JSON sintético existente, marcar Importação de teste sintético.
3. Confirmar FPS constante somente se a origem realmente for CFR. A fixture
   técnica existente foi gerada a 10 FPS constante. VFR continua sem PTS exatos;
   recodificar antes de confirmar. O checkbox não detecta VFR automaticamente.
4. Deixar Referência no Storage vazia se não houve upload; não é uma URL local.
   Quando existir evidência no Storage, fornecer seu object key autorizado.
5. Selecionar deteccoes.json original. O filtro passa automaticamente para
   testes e pendentes; importações reais usam a lista real.

Arquivo técnico disponível:
resultados/testes_tecnicos_etapa3_ac70887b0a/video_fbf068d94c944fbe8182d2ef28ab7ab0/deteccoes.json.
Ele contém quatro observações artificiais em seis frames e não executou YOLO.

Em produção, os dados sintéticos ficam em test_videos_v1 e test_occurrences_v1.
As coleções videos_v1/occurrences_v1 não recebem esses exemplos. Na Origem da
lista, escolher TESTES SINTÉTICOS — separados para consultá-los. Consulta,
detalhe, evidência e revisão aceitam dataset=test explicitamente. Proveniência
demo é exibida como TESTE SINTÉTICO; não há renomeação para dado real.
Modo demo local continua volátil e não utiliza Firestore.

O relatório é validado quanto a schema_version=1, execução completed, fonte,
modelo/classes, FPS/dimensões, contagens, identificadores, campos obrigatórios,
limites das caixas, classe/ID, sequência de frames e tempo estimado frame/FPS.
Confiança inválida, NaN, duplicação de IDs e vínculo de vídeo incorreto são
recusados. O JSON não é executável e caminhos locais não viram URLs públicas.

Proveniência real exige RoadDamageDetector e hash/identificação de treinamento.
Isso não é uma assinatura criptográfica do relatório: o usuário autorizado
continua responsável pela procedência do arquivo. O teste aceita somente a
fixture SyntheticFixtureDetector identificada; não há modelo fictício publicado.

## Consolidação, idempotência e revisão

Critério existente preservado: mesma classe, diferença positiva ≤3 frames e
≤0,5 segundo, IoU ≥0,6; ambiguidade não é unida automaticamente. Um registro é
um candidato a ocorrência, não garantia de dano físico único. Não há associação
entre vídeos, compensação de movimento ou georreferenciamento inventado.

As observações conservam vídeo, frame, tempo, classe, confiança e caixa. O
candidato também conserva nome do vídeo, versão do relatório, execução do
modelo e nome da saída de evidência. Sem Storage/GPS, as referências continuam
ausentes. Risco sugerido indeterminado; confiança não vira severidade.

Importação é idempotente por vídeo/modelo e conteúdo normalizado. Reordenar a
lista de observações não duplica nem muda revisão. Conteúdo alterado para a
mesma identidade retorna 409, sem sobrescrever. Os IDs dos candidatos derivam
da identidade de vídeo/modelo/primeira observação. Se um novo processamento
gerar outro video_id, a deduplicação entre essas execuções não é garantida.
Não fundir vídeos apenas pelo nome ou caminho, pois isso criaria colisões.

Novos candidatos recebem pending. Reimportar um candidato aprovado preserva
status, revisão e histórico; ele não reaparece como pendente por esse motivo.
A mensagem do painel diferencia registros vinculados de novos pendentes.
Limite atual: arquivo 450 KB no painel, envelope HTTP 500 KB, até 400 candidatos
na transação. Relatórios grandes precisam de particionamento auditável; não
truncar ou apagar observações para contornar o limite.

## Testes executados nesta entrega

57 testes passaram: os 41 anteriores, 10 de importação direta e 6 de auditoria.
Log em resultados/testes_importacao_treinamento.log. Fixtures criadas em pastas
temporárias; nenhum dado sintético entrou no dataset de treino real.

Cobertura adicional: JSON original aceito; quatro observações geram um candidato
pendente; sem GPS/evidência inventados; validações de campos/contagens/caixas;
controle de papel; separação das coleções de teste; reimportação estável; 409
para alterações; revisão existente preservada; hash de labels/imagens; órfãos;
grupos cruzados; impossibilidade de sobrescrever preparação.

No navegador: importação do arquivo técnico pelo seletor de arquivos, mensagem
4→1, filtro de testes/pendentes e detalhe com vídeo, quatro observações, sem
modelo real e sem GPS. Evidência em resultados/importacao_stage3_painel.jpg.

No Firestore real: POST autenticado como reviewer, importação e reimportação
HTTP 200, candidato único em test_occurrences_v1, releitura por cliente novo e
ausência do ID na lista real. Estado preservado: pending. Evidência em
resultados/verificacao_firestore_stage3.json. Nenhuma ocorrência real foi
criada/alterada pelo teste. A revisão humana foi verificada nos testes HTTP;
o candidato persistido ficou pendente para o usuário avaliar manualmente.

## Mudanças feitas no projeto nesta entrega

Criados: backend/stage3_import.py e backend/test_stage3_import.py;
inteligencia_artificial/audit_training.py, rdd2022_source.py, export_training.py
e test_training_audit.py; este guia e relatório vinculado no README.

Modificados: backend/main.py (rota direta/escopo de testes), domain.py
(proveniência do vídeo), repository.py (namespace Firestore), import_video.py
(adaptador estrito), test_integration.py (recusa de relatórios incompletos);
frontend/index.html e frontend/js/app.js (upload/seleção de origem/feedback);
prepare_training.py (hash dos labels reais), notebook Colab e ZIP de fontes,
README e relatório final (referências ao estado atual).

Preservados: abertura do sistema, autenticação/permissões, credenciais locais,
detector, processador de vídeos, taxonomia, ausência de GPS/risco inventados.

## Pendências para inferência real

Baixar e auditar RDD2022 em ambiente com espaço/recursos; resolver licença da
distribuição escolhida; revisar grupos/quase duplicatas/negativos e materializar
splits reais; executar Colab piloto/treino/avaliação; revisar métricas e exportar;
instalar pesos e testar imagens e vídeo urbanos reais. O acervo completo, o
treinamento e a precisão do detector continuam não validados nesta entrega.
