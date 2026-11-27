# MPU-VIASENSE MVP integrado

Implementação local de consolidação, revisão humana, API FastAPI e painel HTML/CSS/JS/Leaflet. Firebase Authentication está conectado; leitura e gravação de teste no Firestore foram verificadas. Storage ainda não foi validado. YOLO real continua pendente de dados, recursos e checkpoint treinado.

Instruções atuais, contratos, limites e configuração: [INTEGRACAO.md](docs/INTEGRACAO.md).
Entrega consolidada: [RELATORIO_FINAL_VIASENSE.md](RELATORIO_FINAL_VIASENSE.md).

Início demonstrativo na raiz do projeto:

```powershell
$env:VIASENSE_MODE='demo'
.\.venv\Scripts\python.exe -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
```

Abrir http://127.0.0.1:8000 e escolher **Abrir demonstração local**. Dados demo são explícitos e voláteis; não executar esse modo publicamente. Produção é o padrão e exige configuração Firebase e identidade autorizada.

## Documentação das etapas anteriores

Os registros abaixo preservam o contexto das etapas. Para o estado atual do MVP, prevalecem o guia de integração e o relatório final vinculados acima.

# MPU-VIASENSE

ViaSense identifica e monitora danos viários por visão computacional.
Tecnologias: Python, YOLO, OpenCV, FastAPI, Firebase/Cloud Firestore e interface
HTML/CSS/JavaScript com Leaflet. Não utiliza SQLite.

## Estado atual

Etapas 1 e 2 preparadas. Etapa 3 implementa o pipeline de vídeos, com testes
técnicos de I/O. Não há modelo treinado, dataset convertido, split real ou
métricas de detecção de danos. A validação em vídeo real está pendente.
Não foram implementados Firebase, painel, geolocalização ou gravidade.
Nenhum treinamento, commit ou push.

Caminho real: `C:\Users\debor\Documents\ChatGPT\MPU - VIASENSE\MPU-VIASENSE`.
O caminho direto `Documents\ChatGPT\MPU-VIASENSE` não existe nesta máquina.
O Git está na pasta pai `MPU - VIASENSE`; não criar um repositório aninhado.

## Estrutura

```text
MPU-VIASENSE/
├── inteligencia_artificial/
│   ├── config.py, detector.py, __init__.py
│   ├── processador_video.py, test_processador_video.py
│   ├── check_environment.py, test_preparation.py
│   ├── split_dataset.py, manifest.example.csv
│   ├── data.yaml, training.proposed.yaml
│   ├── requirements.txt
│   ├── DATASETS.md
│   ├── modelos/                       # sem pesos
│   └── datasets/
│       ├── raw/{rdd2022,cracks_and_potholes}/
│       ├── manifests/
│       └── viasense/
│           ├── images/{train,val,test}/
│           └── labels/{train,val,test}/
├── backend/
├── frontend/{css,js}/
├── videos/
├── resultados/
├── .venv/                             # local, ignorada
├── .gitignore
├── requirements.txt
└── README.md
```

## Instalação de IA no Windows x64

Use Python 3.12 e execute os comandos da raiz MPU-VIASENSE.
Em outra máquina, crie o ambiente apenas se `.venv` não existir:

```powershell
py -3.12 -m venv .venv
```

Instale primeiro o par CPU documentado pelo
[PyTorch](https://pytorch.org/get-started/previous-versions/#v291), depois IA:

```powershell
.\.venv\Scripts\python.exe -m pip install torch==2.9.1 torchvision==0.24.1 --index-url https://download.pytorch.org/whl/cpu
.\.venv\Scripts\python.exe -m pip install -r inteligencia_artificial/requirements.txt
.\.venv\Scripts\python.exe -m pip check
```

O requirements da raiz inclui IA e mantém as dependências futuras de backend
(FastAPI, Uvicorn e Firebase Admin). Nas Etapas 2 e 3 instalar apenas o arquivo de IA.
O processamento de vídeos usa as mesmas dependências; nenhuma biblioteca nova foi necessária.
Não instalar duas variantes de OpenCV no mesmo ambiente. A seleção CPU não
comprova ausência de GPU física. CUDA exigirá avaliação de hardware e driver.

Versões efetivas e testes constam no [relatório da Etapa 2](RELATORIO_ETAPA_2.md).
O registro das operações é [environment-report.json](inteligencia_artificial/environment-report.json).
O arquivo
`inteligencia_artificial/requirements-lock.txt`, gerado após a instalação,
registra as dependências transitivas desta máquina Windows/Python 3.12.
Não é um lock multiplataforma nem contém hashes. Para reproduzir, instalar o
par CPU acima e depois usar esse snapshot com `pip install -r`.

## Verificações

```powershell
.\.venv\Scripts\python.exe -m inteligencia_artificial.check_environment
.\.venv\Scripts\python.exe -m unittest inteligencia_artificial.test_preparation -v
.\.venv\Scripts\python.exe -m unittest inteligencia_artificial.test_processador_video -v
```

O primeiro comando verifica importações, tensor CPU, NMS do Torchvision,
codificação/decodificação PNG pelo OpenCV e caminhos de imagens/labels no YAML.
Não baixa nem executa modelos. Configuração Ultralytics fica localmente em
`inteligencia_artificial/.ultralytics/`, ignorada. Os testes usam fixtures de
contratos isoladas; não representam resultados de detecção.

## Dados e classes

| ID | Classe | RDD2022 |
|---|---|---|
| 0 | buraco | D40 |
| 1 | rachadura_longitudinal | D00 |
| 2 | rachadura_transversal | D10 |

Fontes, licenças, limitações e procedimentos estão em
[DATASETS.md](inteligencia_artificial/DATASETS.md).
RDD2022 usa XML Pascal VOC e precisa de conversão. O conjunto brasileiro usa
máscaras e exige reanotação para diferenciar a orientação das rachaduras.
D20 fica fora da taxonomia. Não há conversor executado ou dados reais divididos.

Após inventário e deduplicação, preencha o cabeçalho de `manifest.example.csv`
com IDs reais, grupos de sequência/rota/sessão revisados e SHA-256 calculado dos
bytes de cada imagem. Não usar o nome de cada frame como um grupo independente.

```powershell
.\.venv\Scripts\python.exe -m inteligencia_artificial.split_dataset inteligencia_artificial/datasets/manifests/inventory.csv inteligencia_artificial/datasets/manifests/splits.csv --seed 42
```

O planejador não sobrescreve saídas e recusa IDs/hashes repetidos, grupos
vazios e menos de três grupos. Divide aproximadamente 70/15/15 por grupo,
não por número de imagens. Não copia, converte, estratifica classes ou verifica
os hashes contra as imagens. Quase duplicatas e origem das sequências exigem
revisão humana. Depois materializar os pares YOLO em imagens/labels por split.
Pastas vazias não constituem dados de treinamento.

## Detector para uma imagem local

`config.py` centraliza caminhos, classes e parâmetros iniciais: confiança 0,25,
IoU 0,45, tamanho 640, CPU e máximo de 100 caixas. Ainda não foram calibrados.
Pesos relativos são resolvidos a partir da pasta `inteligencia_artificial`.

Após treinamento aprovado, fornecer `modelos/viasense.pt` e, ao lado,
`viasense.json` com os campos reais:

- `task`: `detect`;
- `classes`: `["buraco", "rachadura_longitudinal", "rachadura_transversal"]`;
- `training_run`: identificador do treinamento;
- `dataset_version`: versão dos dados e splits;
- `sha256`: hash real do checkpoint.

Nenhum manifesto fictício foi criado. Usar somente checkpoints confiáveis:
`.pt` pode carregar código serializado. O hash detecta alterações; manifesto e
nomes de classes não comprovam qualidade ou treinamento sozinhos. Revisar a
procedência, o relatório de treino e as métricas antes de aceitar um artefato.

Após cumprir os pré-requisitos:

```powershell
.\.venv\Scripts\python.exe -m inteligencia_artificial.detector caminho/para/imagem.jpg
```

O retorno é JSON com classe, confiança e caixa `xyxy` em pixels da imagem
original. Confiança não é gravidade nem probabilidade calibrada. Sem modelo,
o comando encerra com mensagem e código 2; não baixa pesos nem produz caixas.
Esse comando continua aceitando somente uma imagem. Para vídeos locais use o
módulo abaixo. URLs e streams não são aceitos. Não há mapas.

## Processamento de vídeos — Etapa 3

Após fornecer pesos treinados confiáveis e o manifesto descrito acima, colocar
um vídeo real de via urbana em `videos/`. Da raiz MPU-VIASENSE:

```powershell
.\.venv\Scripts\python.exe -m inteligencia_artificial.processador_video videos/minha_via.mp4
```

Esse nome é apenas exemplo de comando: nenhum vídeo real acompanha o projeto.
Para outro checkpoint local, com manifesto de mesmo nome-base:

```powershell
.\.venv\Scripts\python.exe -m inteligencia_artificial.processador_video videos/minha_via.mp4 --weights modelos/meu_modelo.pt
```

Pesos relativos são resolvidos a partir de `inteligencia_artificial`; vídeos
relativos são resolvidos a partir do diretório de execução. O destino padrão é
sempre `resultados/`, ancorado na raiz do projeto.

O pipeline valida existência, extensão, tamanho, abertura, primeiro frame e
FPS. Carrega o detector uma única vez, valida hash/classes e processa todos os
frames sequencialmente por `detect_frame()`. A inferência é compartilhada com
`detect_image()`, sem escrever imagens temporárias em disco.

Cada execução bem-sucedida cria um diretório novo:

```text
resultados/video_<id_da_execucao>/
├── marcado.mp4
└── deteccoes.json
```

O MP4 exibe caixas, tipo de dano, confiança e contador de frames. Usa codec
`mp4v`, mantém o FPS nominal e as dimensões decodificadas e não preserva áudio.
As dimensões devem ser pares para evitar cortes silenciosos do encoder.
O MP4 é reaberto e todos os frames são decodificados para conferir a saída.
Não há janela de reprodução automática: as marcações ficam no arquivo salvo.

O JSON contém proveniência do vídeo e do checkpoint, parâmetros, classes,
lista incremental de observações e resumo. Cada observação registra:

- `detection_id` e `video_id`;
- `frame_index` (base zero) e `frame_number` (base um);
- `timestamp_seconds`, estimado por `frame_index / FPS nominal`;
- `class_id`, `damage_type`, `confidence` e `bbox_xyxy` em pixels do frame original.

`detection_observations` e `observations_by_class` contam observações por frame,
não danos únicos. O mesmo buraco pode gerar registros em vários frames.
`unique_road_occurrences` é `null`: não há rastreamento ou deduplicação temporal.
Não há campos GPS, gravidade ou localização inventada.

Os tempos são estimativas em base de FPS nominal. Vídeos com taxa variável
podem perder o alinhamento temporal exato; recodificar para FPS constante antes
da avaliação, se necessário. O OpenCV não diferencia com segurança toda falha
de decodificação de EOF. O pipeline compara a quantidade lida à declarada quando
disponível e recusa divergências; contagens incorretas no contêiner também podem
causar recusa. Sem contagem declarada, o JSON explicita que não foi verificada.
Isso é integridade básica, não certificação de ausência de corrupção.

As observações são escritas incrementalmente para limitar memória. Arquivos
com sufixo parcial só são publicados com nomes finais após sucesso e validação
do MP4. Erros liberam captura/encoder, removem arquivos da própria execução e
não sobrescrevem saídas antigas. O CLI retorna 2 em erro e 130 ao interromper
com Ctrl+C. Uma queda abrupta do processo/sistema pode deixar arquivos parciais.

O CLI não possui modo para pular YOLO ou usar detecções de teste. Sem checkpoint,
falha e não publica resultados. Os testes automatizados usam um substituto
identificado como `SyntheticFixtureDetector`, exclusivamente com `unittest.mock`.
Eles validam codecs, frames, desenho e correspondência JSON, não a identificação
de danos reais. Uma amostra técnica preservada fica sob
`resultados/testes_tecnicos_etapa3_*/`, com aviso explícito de conteúdo sintético.
Ela não deve ser usada como evidência de funcionamento do YOLO.

Para validar de ponta a ponta faltam: checkpoint próprio com manifesto, imagem
real de validação e vídeo real adequado. Nenhum peso genérico foi utilizado.
Consulte o [relatório da Etapa 3](RELATORIO_ETAPA_3.md) para os resultados executados e pendências.

## Proposta de treinamento — aguarda aprovação

`training.proposed.yaml`: YOLO11n, 50 épocas, 640 pixels, batch 2, seed 42,
CPU, workers 0. Peso genérico seria apenas inicialização de transfer learning
futura; não é detector de danos pronto e não foi baixado. O custo em CPU pode
ser alto; ajustar hardware, batch e épocas antes da autorização. Não há script
ou comando de treino em execução.

Antes de treinar: aprovar fontes/subconjuntos, converter e revisar anotações,
auditar splits, revisar distribuição por classe/país/câmera e negativos,
definir hardware/orçamento e aprovar a configuração. Reservar teste independente
e reportar precisão, recall e mAP por classe, com limitações no contexto brasileiro.

## Segurança e GitHub

Credenciais futuras ficam em `credenciais/`, ignorada. `.env`, chaves,
datasets, modelos, vídeos, resultados e `.venv` são ignorados; somente marcadores
de pastas de dados entram no Git. Não foram criadas credenciais ou serviços.
Revisar arquivos antes de adicionar: `.gitignore` não detecta todo segredo nem
remove conteúdo já rastreado.

Ultralytics oferece [AGPL-3.0 ou licença Enterprise](https://www.ultralytics.com/license).
A licença do projeto e sua distribuição no GitHub ainda serão definidas pelo
responsável, respeitando também as licenças dos dados.

Aguardar validação desta entrega e aprovação antes de treinamento ou outra etapa.

## Finalização da Etapa 2

Plano, recursos, preparação VOC/YOLO e publicação do checkpoint: [PLANO_TREINAMENTO.md](inteligencia_artificial/PLANO_TREINAMENTO.md). Treinamento ainda depende de dados reais auditados e aprovação.


## Abrir sem editor

No Explorador de Arquivos, abra a pasta do projeto e dê dois cliques em ABRIR_VIASENSE.cmd. O iniciador verifica a configuração local, inicia o backend em segundo plano se necessário e abre o navegador. Requer a pasta .venv e as credenciais locais já configuradas. O log fica em resultados/servidor.log. Abrir index.html sozinho não inicia a API.

Para editar no VS Code, abra MPU-VIASENSE.code-workspace. Isso não é necessário para usar o sistema.

## Treinamento YOLO e importação direta de JSON

Atualização de 16/11/2026: o painel aceita o JSON original da Etapa 3. Testes sintéticos têm seleção explícita e coleções Firestore separadas. Notebook Colab atualizado com fonte oficial, auditoria e exportação de checkpoint/manifesto/métricas. Treinamento ainda não executado.

Instruções e mudanças desta entrega: [IMPORTACAO_E_TREINAMENTO.md](docs/IMPORTACAO_E_TREINAMENTO.md).
