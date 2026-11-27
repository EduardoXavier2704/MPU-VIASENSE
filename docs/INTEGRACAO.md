# Operação do MVP integrado ViaSense

Atualização de 16/11/2026: Authentication e Firestore já foram conectados; importação direta e coleções de teste separadas estão em [IMPORTACAO_E_TREINAMENTO.md](IMPORTACAO_E_TREINAMENTO.md). Os limites e resultados históricos abaixo não substituem essa atualização.


## Implementação e validação

O MVP local integra contratos, consolidação, revisão humana, API e painel.
O treino/inferência de danos e serviços Firebase reais continuam pendentes.
Não apresentar os testes de software como comprovação de reconhecimento de
danos, segurança viária ou operação embarcada em ônibus.

## Arquitetura

Vídeo local → detector/frame → JSON da Etapa 3 → adaptador v1 → API autenticada
→ candidatos consolidados → sugestão indeterminada → revisão humana → histórico.
Em produção, candidatos e decisões ficam no Firestore e evidências no Storage.
Em demo, somente o repositório em memória é usado; perde dados ao encerrar.
O Firebase Authentication verifica identidade e claims; não há banco alternativo.

As anotações originais Anotaçôes.docx foram lidas sem modificar o documento.
O usuário confirmou expressamente a adoção do escopo integrado das Etapas 4–8.
O PDF de problemas não foi encontrado no caminho Downloads verificado.

## Instalação e execução local

Usar Python da `.venv` existente na raiz MPU-VIASENSE:

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
$env:VIASENSE_MODE='demo'
.\.venv\Scripts\python.exe -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
```

Abrir http://127.0.0.1:8000. O frontend é servido pela própria FastAPI; não abrir
index.html por file:// nem usar um segundo servidor. Clique em Abrir demonstração
local, Criar exemplo DEMO e Abrir. Escolha decisão/risco, justifique e registre.
O exemplo é sintético, sem YOLO, sem GPS e sem Firebase real. Indicadores vêm do
repositório demonstrativo, não de números decorativos. A decisão final fica
separada da sugestão e é auditada com responsável e horário UTC.
Não expor modo demo à rede pública. O login demo não é autenticação real.

## Contratos e consolidação

OpenAPI: /docs; configuração pública: /api/v1/config. Modelos Pydantic em
backend/domain.py rejeitam campos extras, números não finitos, classes e GPS
inválidos. Observação não é ocorrência confirmada.

- Importação: POST /api/v1/videos/import, contrato ImportVideo v1.
- Consulta: GET /api/v1/occurrences, filtros tipo/risco/status. Limite de 500
  registros, sem paginação nesta versão. Datas de criação são filtradas no painel.
- Detalhe e evidências: GET /api/v1/occurrences/{id} e /evidence.
- Revisão: POST /api/v1/occurrences/{id}/reviews, com expected_revision.
- Identidade: GET /api/v1/me. Sessão demo só existe com modo demo explícito.

Estados: pending → approved ou rejected; revisão posterior mantém histórico.
Concorrência usa revisão esperada e transação Firestore; conflitos retornam 409.
Importação é idempotente por vídeo/modelo/conteúdo. Mudança do conteúdo para a
mesma identidade exige resolução explícita, sem substituir decisões existentes.
O usuário não informa uid da revisão; a API utiliza identidade autenticada.

Consolidação v1: mesma classe, intervalo positivo ≤3 frames e ≤0,5 s, IoU ≥0,6;
se houver mais de um candidato compatível, não une automaticamente. Sem
associação entre vídeos, compensação do movimento da câmera ou geometria 3D.
Pode separar o mesmo dano ou juntar objetos sobrepostos; são candidatos para
revisão, nunca contagem garantida de danos únicos. IDs são hashes estáveis do
vídeo/modelo/primeira observação. As observações e a versão do modelo são retidas.

## Risco e GPS

Categorias disponíveis: leve, medio, alto, indeterminado. Não há evidência
suficiente para sugerir severidade física a partir de confiança/caixas em pixels.
Regra v1 é explícita: sugerir indeterminado até obter contexto e avaliação humana.
O revisor pode aprovar, alterar ou rejeitar, com justificativa obrigatória.
Não há alegação de classificação científica ou profundidade estimada.

GPS é opcional: lista de {timestamp_seconds, latitude, longitude, source}, com
source real ou test. Associação ao primeiro timestamp da ocorrência somente
se a amostra mais próxima estiver a ≤0,5 s. Sem interpolação; sem coordenadas
próximas, location=null. Fonte test é proibida em importação real. Sem GPS, o
registro continua na lista, mas não recebe marcador. O centro mundial inicial
do mapa é apenas enquadramento, não localização de ocorrência.

O backend recusa timing=variable_fps. O adaptador exige confirmação explícita
de FPS constante; ele não detecta VFR sozinho. Recodificar/inspecionar a origem
antes da confirmação. O processador antigo preserva sua base nominal documentada.

## Importar JSON produzido pela Etapa 3

```powershell
.\.venv\Scripts\python.exe -m backend.import_video caminho/deteccoes.json --provenance real --confirm-constant-fps
```

Sem --send, somente valida/adapta e imprime o contrato. Para enviar, definir
VIASENSE_API_TOKEN com ID token válido e acrescentar --send. Não salvar token
em arquivo versionado. --gps aceita arquivo JSON no formato descrito. A origem
real exige RoadDamageDetector e hash de modelo; fixture sintética não pode ser
reclassificada como real. A API de produção recusa proveniência demo.

Para repetir o fluxo técnico completo sem modelo: executar o teste
backend.test_integration.BoundaryTests.test_actual_saved_stage3_fixture_import.
Ele cria MP4 sintético, processa com substituto identificado, converte o JSON,
importa pela API demonstrativa e verifica consolidação. Outros testes verificam
revisão/autorização. Os arquivos temporários não integram o dataset real.

## Configurar Firebase real somente quando autorizado

Nenhum projeto, usuário, bucket ou serviço real foi criado. .env.example lista
nomes sem credenciais; o aplicativo NÃO lê automaticamente um arquivo .env.
Definir variáveis no terminal/processo ou gestor de segredos:

- VIASENSE_MODE=production e VIASENSE_ENABLE_FIREBASE=true;
- FIREBASE_PROJECT_ID e FIREBASE_STORAGE_BUCKET do projeto autorizado;
- GOOGLE_APPLICATION_CREDENTIALS apontando a conta de serviço em credenciais/;
- FIREBASE_WEB_API_KEY: chave pública Web para login Authentication, nunca chave administrativa.

Habilitar Authentication por e-mail/senha, criar usuários e atribuir custom
claims role=viewer, reviewer ou admin por procedimento administrativo autorizado.
viewer consulta; reviewer/admin importam e revisam. Tokens são verificados pelo
Admin SDK com checagem de revogação. Sessão frontend é em memória e não renova
automaticamente o ID token: entrar novamente após expiração.

Criar Firestore e Storage na região/projeto aprovados. Coleções: videos_v1
(proveniência/importações) e occurrences_v1 (candidatos, observações e histórico
embutidos). Identidades são administradas pelo Authentication; não duplicamos
senhas no Firestore. Regras firestore.rules/storage.rules negam acesso direto
dos clientes; somente o backend Admin e URLs assinadas servem evidências.
Revisar permissões IAM mínimas. Regras e IAM não foram publicados nem testados
contra serviços reais ou emuladores nesta execução.

Upload explícito de evidência confiável após configurar o projeto:

```powershell
.\.venv\Scripts\python.exe -m backend.upload_evidence caminho/marcado.mp4
```

O comando grava objeto por SHA-256, impede sobrescrita e retorna a referência
evidence_v1/…; incluí-la como evidence_object no contrato de importação. A API
gera URL assinada de leitura por 5 minutos somente para usuário autenticado.
Upload, URLs assinadas, revogação e persistência reais não foram exercitados.
Esses comandos podem consumir cota/custo do projeto quando usados; não foram
executados agora. Em demo não há upload nem URLs de evidências fictícias.

Limites MVP: corpo HTTP ≤500 KB, ≤400 candidatos por transação, ≤100 revisões
por ocorrência, lista ≤500. Dividir vídeos longos em unidades auditáveis antes
de exceder limites. Sem fila distribuída ou processador de uploads HTTP; vídeo
é processado pela CLI existente. Instabilidade externa retorna erro, não troca
silenciosamente produção por memória.

## Vídeos e painel

O MP4 original mp4v pode não tocar no navegador. Não foi encontrado FFmpeg no
PATH verificado; a transcodificação H.264 e sua validação real estão pendentes.
O painel informa erro de reprodução, sem declarar compatibilidade. Áudio é
opcional e continua não preservado. Captura, contagem, JSON e limpeza de exceções
da Etapa 3 continuam protegidos pelos 24 testes. Queda abrupta ainda pode deixar
parciais; não importar arquivos .partial ou status diferente de completed.

Leaflet 1.9.4 e tiles OpenStreetMap são externos: exigem conectividade e devem
ter termos/capacidade avaliados antes de operação em escala. Sem tiles/GPS,
a revisão textual permanece disponível. Não houve envio de GPS real nesta execução.

## Treinamento externo e dados

Notebook treinamento_externo/ViaSense_Colab.ipynb e ZIP de fontes sanitizadas
preparados; sem dados, credenciais, pesos ou outputs executados. GPU e autorização
são verificadas antes do piloto de uma época. O notebook não foi executado no
Colab; ajustes de caminho e auditoria do dataset continuam necessários.
Retornar best.pt, histórico, argumentos e preparation.json para publicação
pelo módulo existente. Nunca usar peso genérico como detector de danos pronto.

A API oficial https://api.figshare.com/v2/articles/21431547 respondeu 200 e
listou o ZIP de 13.264.172.619 bytes. Evidência: docs/rdd2022-source.json.
Não foi baixado nem extraído o acervo; o HEAD do arquivo e seu resultado estão
registrados. O 403 do link S3 anterior não implica indisponibilidade total.
Continuam necessárias auditoria dos dados, grupos, classes e negativos reais.

## Testes e aceite

```powershell
.\.venv\Scripts\python.exe -m unittest backend.test_mvp backend.test_integration inteligencia_artificial.test_preparation inteligencia_artificial.test_processador_video -v
.\.venv\Scripts\python.exe -m pip check
node --check frontend/js/app.js
```

Aceite de software: contratos, autorização, idempotência, conflitos, GPS,
consolidação, risco indeterminado, histórico e regressões passam; painel executa
login/importação/revisão demonstrativa visível. Aceite operacional continua
separado: definir metas de precisão/recall/mAP por classe antes de consultar
teste reservado, treinar/avaliar, validar imagens e vídeo urbanos independentes,
testar Firebase real e segurança/performance na infraestrutura de destino.

Não foram realizados commit, push, treinamento pesado, publicação externa ou
operações pagas. Implementação de MVP não equivale a sistema operacionalmente validado.
