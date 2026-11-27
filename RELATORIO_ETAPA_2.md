# MPU-VIASENSE — relatório da Etapa 2

Data de referência da solicitação: 12/11/2026.

## 1. Inspeção e arquivos

Projeto localizado em `Documents/ChatGPT/MPU - VIASENSE/MPU-VIASENSE`.
O caminho direto `Documents/ChatGPT/MPU-VIASENSE` não existia. Foi mantida a
cópia de trabalho existente e o Git da pasta pai, sem criar repositório aninhado.
As sete pastas da Etapa 1, README, requirements, `.gitignore` e Python isolado
foram conferidos antes das alterações. Nenhum arquivo do backend/frontend foi
alterado. Não houve commit ou push.

Arquivos modificados: `README.md`, `.gitignore`, `requirements.txt` da raiz.

Arquivos criados em `inteligencia_artificial/`:

- `__init__.py`, `config.py`, `detector.py`;
- `requirements.txt`, `requirements-lock.txt`, `environment-report.json`;
- `data.yaml`, `training.proposed.yaml`;
- `split_dataset.py`, `manifest.example.csv` (somente cabeçalho);
- `check_environment.py`, `test_preparation.py`, `DATASETS.md`.

Este relatório também foi criado na raiz do projeto.

```text
inteligencia_artificial/
├── modelos/                       # sem pesos
└── datasets/
    ├── raw/
    │   ├── rdd2022/
    │   └── cracks_and_potholes/
    ├── manifests/
    └── viasense/
        ├── images/
        │   ├── train/
        │   ├── val/
        │   └── test/
        └── labels/
            ├── train/
            ├── val/
            └── test/
```

Pastas de dados contêm apenas `.gitkeep`. Pesos, dados, segredos e ambiente
virtual continuam ignorados pelo Git. A exceção dos marcadores de subpastas
foi acrescentada sem liberar o versionamento de imagens ou anotações.

## 2. Ambiente e dependências efetivamente instaladas

| Componente | Versão |
|---|---|
| Python x64 | 3.12.0 |
| pip | 23.2.1 |
| Ultralytics | 8.4.211 |
| OpenCV (`opencv-python`) | 4.14.0.94 |
| PyTorch | 2.9.1+cpu |
| Torchvision | 0.24.1+cpu |
| NumPy | 2.5.4 |
| PyYAML | 6.0.3 |

As seis dependências diretas foram fixadas nas versões testadas. O snapshot
com 40 dependências instaladas está em `inteligencia_artificial/requirements-lock.txt`.
O par CPU foi obtido pelo índice oficial PyTorch; os demais pacotes, pelo PyPI.
O primeiro acesso restrito não encontrou wheels; uma tentativa de download
expirou. A repetição com acesso de rede e timeout maior concluiu a instalação.
Não há instalação incompleta pendente.

`torch.cuda.is_available()` retornou `False`, e `torch.version.cuda` retornou
`None`: este é um build CPU. A consulta do Windows ao hardware gráfico foi
negada; isso não comprova ausência de GPU física. Não foi configurado CUDA.

FastAPI, Uvicorn e Firebase Admin permanecem declarados para etapas futuras;
a instalação desta etapa utilizou somente o arquivo de IA e suas transitivas.
O SDK de plataforma Ultralytics veio como dependência do próprio pacote;
nenhuma conta, integração ou serviço externo foi configurado.

## 3. Datasets pesquisados

Fontes originais, licenças, formatos e limites estão em
[DATASETS.md](inteligencia_artificial/DATASETS.md).

- RDD2022: candidato inicial para as três classes; disponibilização oficial
  localizada. Anotações exigem conversão para YOLO. O teste oficial não tem
  rótulos publicados para avaliação local supervisionada.
- Cracks and Potholes in Road Images: fonte original V4 localizada; conjunto
  complementar brasileiro de segmentação, condicionado à reanotação da
  orientação das rachaduras e revisão das caixas derivadas das máscaras.

O acesso às páginas foi verificado. Não houve download integral dos acervos,
inventário local dos rótulos, conversão, divisão real ou revisão de imagens.
Disponibilidade documental não equivale a download integral verificado.

## 4. Mapeamento de classes

| ID | ViaSense | RDD2022 | Conjunto brasileiro |
|---|---|---|---|
| 0 | buraco | D40 | POTHOLE, após conversão/revisão |
| 1 | rachadura_longitudinal | D00 | CRACK, após reanotação |
| 2 | rachadura_transversal | D10 | CRACK, após reanotação |

D20 e outros rótulos sem correspondência exigem quarentena/revisão, sem
conversão arbitrária. LANE não é dano. Imagens com anotação incompleta não
devem ser transformadas em negativos nem gerar omissões silenciosas de danos.

## 5. Situação do detector

`detector.py` fornece inferência em uma imagem local quando houver checkpoint
próprio confiável. Confere manifesto, SHA-256, tarefa de detecção e ordem exata
das três classes. Não baixa pesos automaticamente nem aceita classes COCO.
Recusa vídeos, URLs e streams. `config.py` centraliza classes, caminhos e
parâmetros iniciais (confiança 0,25; IoU 0,45; 640 pixels; CPU; máximo 100 caixas).

Não há pesos treinados. Portanto não houve inferência real de danos, cálculo
de métricas ou validação da precisão do detector. A qualidade não pode ser
comprovada por nomes de classes, manifesto ou hash: exigirá treinamento,
proveniência e avaliação independente. Não foram criadas detecções fictícias.

## 6. Testes e resultados reais

| Verificação | Resultado |
|---|---|
| Interpretador isolado na `.venv` | OK |
| Importações Ultralytics/YOLO, OpenCV, PyTorch, Torchvision, NumPy e PyYAML | OK |
| Operação de tensor em CPU | OK |
| NMS compilado do Torchvision | OK |
| PNG em memória: codificar e decodificar pelo OpenCV | OK |
| Conversão NumPy → tensor PyTorch → NumPy | OK |
| Classes do YAML iguais à configuração central | OK |
| Caminhos/pastas de imagens e labels dos três splits | OK |
| Compilação sintática dos módulos Python | OK |
| `pip check` | `No broken requirements found.` |
| Suíte `unittest` | 11 testes aprovados |
| CLI sem checkpoint | Código 2, mensagem de modelo ausente, sem caixas |
| CLI de split com manifesto vazio | Código 2, nenhum arquivo de saída criado |
| Exclusão Git: dados, anotações, pesos, `.env`, `.venv` e settings locais | 6 cenários aprovados |
| Marcadores de datasets versionáveis | 10 marcadores aprovados |
| Diretórios de dados e modelos sem imagens/pesos reais | Confirmado |

Os onze testes cobrem mapeamento, parâmetros inválidos, recusa de classes
genéricas/ordem trocada, ausência de modelo, contrato e integridade de manifesto,
splits sem cruzar grupos, determinismo, IDs/hashes repetidos, grupos inválidos
e recusa de vídeo antes da inferência. Usam fixtures identificadas como testes,
sem apresentar caixas sintéticas como danos detectados.

O planejador exige grupos de sequência/rota/sessão revisados, usa seed 42 e
divide aproximadamente 70/15/15 por grupos. Recusa duplicatas exatas pelo hash
informado. Não calcula hashes, identifica sequências, detecta quase duplicatas,
estratifica classes, copia imagens ou converte anotações. Não se pode afirmar
ausência de vazamento em dados reais antes de executar e revisar esse processo.

Registro de ambiente: [environment-report.json](inteligencia_artificial/environment-report.json).
Comandos reproduzíveis constam no [README](README.md).

## 7. Pendências e aprovação para treinamento

1. Aprovar fonte/subconjunto e obter os dados com proveniência e licenças.
2. Inventariar rótulos, converter e revisar as anotações; reanotar orientações
   do conjunto brasileiro se ele for incluído. Ainda não há conversor implementado.
3. Deduplicar imagens, revisar quase duplicatas, identificar rotas/sequências,
   gerar manifesto real e auditar distribuição por classe/país/câmera dos splits.
4. Materializar pares YOLO completos e revisar negativos. Reservar teste
   independente sem usá-lo para ajuste de parâmetros.
5. Definir hardware, tempo e orçamento. A proposta em
   `inteligencia_artificial/training.proposed.yaml` prevê YOLO11n, 50 épocas,
   batch 8, 640 pixels, CPU, workers 0 e seed 42; pode ser cara em CPU.
6. Revisar a configuração e autorizar expressamente antes de treinar. O peso
   genérico proposto serviria só à inicialização de transfer learning futuro,
   não à detecção pronta de danos. Nenhum peso genérico foi baixado.
7. Definir a licença do projeto para publicação no GitHub, considerando
   Ultralytics e os datasets. Não foi escolhida uma licença em nome do usuário.

A entrega prepara a Etapa 2. Aguardar validação e aprovação antes de avançar.
