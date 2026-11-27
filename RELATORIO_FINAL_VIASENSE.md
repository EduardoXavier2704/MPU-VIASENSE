# ViaSense relatório final da implementação integrada do MVP

## Conclusão e alcance

O usuário confirmou a adoção do escopo integrado descrito em Anotaçôes.docx.
Foi implementado um MVP local com API, contratos, consolidação, revisão humana,
integração Firebase configurável e painel, preservando detector e vídeo.
Implementação de software e validação operacional são resultados distintos.
**O ViaSense ainda NÃO está validado com YOLO treinado, vídeo urbano e Firebase reais.**

Não houve treinamento, publicação externa, configuração de serviços reais,
commit, push, custos externos ou exclusões destrutivas. O documento original
não foi alterado. Não foi encontrado o PDF adicional no caminho verificado.

## Funcionalidades implementadas

- Contratos v1 e validação de entrada para vídeos, observações, GPS e revisões.
- Consolidação temporal por classe/IoU e IDs estáveis; candidatos sujeitos a
  revisão, sem promessa de identificação única de danos entre vídeos.
- Risco sugerido separado do final. Regra auditável mantém indeterminado quando
  faltam atributos físicos/contextuais. Leve, medio e alto são opções humanas.
- Revisão com justificativa, identidade, UTC, histórico e controle de concorrência.
- FastAPI com consulta, importação, detalhes, evidências, revisão e identidade.
- Claims viewer/reviewer/admin, ID token Firebase com revogação, produção fechada
  sem configuração e modo demo explicitamente separado, em memória volátil.
- Adaptador Firestore com importação idempotente e revisão transacional.
- Upload explícito ao Storage por hash, sem sobrescrita; referência na ocorrência
  e URL assinada temporária para leitura autenticada.
- GPS opcional e associação temporal limitada; dados de teste identificados e
  proibidos em importação real. Sem GPS, sem marcador artificial.
- Painel HTML/CSS/JS e Leaflet: login, indicadores, lista, filtros, mapa, detalhes,
  importação de contrato, evidências, revisão e histórico; estados de erro/vazio.
- Adaptação do JSON da Etapa 3 para API. VFR é recusado no contrato; importador
  exige confirmação externa de FPS constante, sem alegar detecção automática.
- Negativos VOC aceitos somente com negative_reviewed=true no inventário
  revisado; D20 e desconhecidos continuam recusados, sem virar fundo.
- Notebook Colab com treino desativado e ZIP de fontes sem dados/pesos/segredos.

## O que foi realmente testado

41 testes automatizados aprovados, incluindo os 24 anteriores e 17 novos de
domínio/API/integração. Log: resultados/testes_integrados.log. Foram exercitados:
autenticação requerida; proibição de login demo em produção; claims com SDK
substituído; papéis; validação GPS/classes/VFR; corpo excessivo; idempotência;
conflitos; histórico; consolidação; negativos; conversão numérica VOC; recusa
de fixture como produção; upload bloqueado sem configuração; fluxo de MP4
sintético → processador com substituto identificado → JSON → API demonstrativa.

O teste integrado cria arquivos temporários, sem depender de dados ignorados
pelo Git para funcionar em outra cópia do projeto. Os dados sintéticos não
foram adicionados ao dataset real.

No navegador foram verificados login demonstrativo, estado vazio, importação
de exemplo DEMO, indicadores, lista, abertura, aprovação com risco medio,
justificativa, histórico e preservação da decisão ao reabrir. A sugestão
indeterminado permaneceu separada. Screenshot: resultados/preview_mvp.png.
Sem GPS não apareceu marcador. Mapa/tiles externos carregaram nessa sessão.
Não foi feita uma bateria completa entre navegadores ou em celular.

node --check aprovou o JavaScript; módulos Python compilaram; pip check retornou
No broken requirements found. Notebook: JSON e sintaxe dos blocos Python
validados, sem células executadas ou outputs. Arquivo ZIP de fontes preparado.

O aviso de depreciação do Starlette sobre httpx foi observado; testes passaram,
mas a migração do cliente de testes deverá ser avaliada antes de atualizar o
snapshot. O erro moov atom not found vem do caso de vídeo corrompido esperado.

## Dependências e recursos

Instalados FastAPI 0.162.5, Uvicorn 0.54.0 e Firebase Admin 7.8.0, com transitivas.
Snapshot completo: requirements-integrado-lock.txt. Permanecem Ultralytics
8.4.211, PyTorch 2.9.1+cpu, Torchvision 0.24.1+cpu, OpenCV 4.14.0.94,
NumPy 2.5.4 e PyYAML 6.0.3. Usar a distribuição CPU previamente documentada
antes de reproduzir o snapshot nesta máquina Windows/Python 3.12.

A medição disponível registrou 4 threads, 3,9 GiB RAM total e apenas 0,3 GiB
livres; PyTorch sem CUDA. Por isso não foi iniciado treino pesado. A execução
externa exige GPU/RAM adequadas e dados auditados; notebook não foi executado.

## Dados e bloqueio HTTP

A API oficial Figshare respondeu 200 e listou o RDD2022 completo com
13.264.172.619 bytes, DOI 10.6084/m9.figshare.21431547.v1. O HEAD do arquivo
também respondeu 200. URL e MD5 fornecidos pela fonte estão registrados em
docs/rdd2022-source.json. O acervo NÃO foi baixado, extraído ou auditado.
Logo, há uma alternativa oficial identificada ao 403 anterior; não há ainda
conjuntos reais de treino/validação/teste materializados.

Há divergência documental de licença: metadados Figshare dizem CC BY 4.0;
o repositório dos autores informa CC BY-SA 4.0 para imagens. Conferir as
condições do pacote escolhido antes de redistribuir dados/derivados; não
escolhemos silenciosamente a condição mais permissiva. Fontes originais:
https://api.figshare.com/v2/articles/21431547 e
https://github.com/sekilab/RoadDamageDetector.

O conjunto brasileiro permanece fora do treino automático das três classes.
Existe uma imagem real reservada para inspeção qualitativa, sem inferência.

## Arquivos criados e modificados nesta missão

Criados: backend/__init__.py, domain.py, repository.py, main.py, import_video.py,
upload_evidence.py, test_mvp.py e test_integration.py; frontend/index.html,
frontend/css/app.css e frontend/js/app.js; .env.example; firestore.rules;
storage.rules; docs/INTEGRACAO.md e docs/rdd2022-source.json;
treinamento_externo/ViaSense_Colab.ipynb e viasense_treino_fonte.zip;
requirements-integrado-lock.txt; este relatório.

Modificados: README.md, inteligencia_artificial/prepare_training.py e
inteligencia_artificial/PLANO_TREINAMENTO.md. Detector e processador de vídeo
foram preservados nesta missão. Artefatos de QA em resultados/ ficam ignorados.

## Como iniciar e reproduzir

Da raiz C:\Users\debor\Documents\ChatGPT\MPU - VIASENSE\MPU-VIASENSE:

```powershell
$env:VIASENSE_MODE='demo'
.\.venv\Scripts\python.exe -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
```

Abrir http://127.0.0.1:8000. Escolher Abrir demonstração local, Criar exemplo
DEMO e Abrir, preencher revisão e registrar. Ao encerrar o processo, os dados
demo são perdidos. O servidor de QA desta execução foi encerrado ao final;
use o comando para iniciar uma nova sessão. Não expor demo publicamente.

```powershell
.\.venv\Scripts\python.exe -m unittest backend.test_mvp backend.test_integration inteligencia_artificial.test_preparation inteligencia_artificial.test_processador_video -v
.\.venv\Scripts\python.exe -m pip check
node --check frontend/js/app.js
```

Fluxos de vídeo, importação JSON, GPS, Storage, Firebase, contratos e treinamento
estão em docs/INTEGRACAO.md. OpenAPI disponível em /docs com servidor iniciado.

## Configurações que dependem do responsável

Projeto Firebase autorizado, Firestore, bucket Storage, Authentication por
e-mail/senha, usuários e custom claims, IAM e conta de serviço confiável. Definir
variáveis indicadas em .env.example no processo; o arquivo não é carregado
automaticamente. Nenhuma credencial real foi criada ou incluída.

As regras de acesso direto negado foram preparadas, mas não publicadas. Firebase
real e emuladores não foram executados; autenticação SDK e repositório tiveram
substitutos de teste onde aplicável. Persistência transacional real, uploads,
URLs assinadas e revogação devem ser validados no projeto de destino.

## Limites e próximas ações necessárias

1. Obter os dados oficiais no ambiente de treino, resolver a licença da versão,
   auditar sequências/duplicatas, converter e revisar os três splits e negativos.
2. Definir critérios de aceite por classe antes do teste reservado; treinar,
   avaliar e devolver checkpoint/histórico/preparação. Publicar só após revisão.
3. Testar imagens independentes das três classes e vídeo urbano real; obter GPS
   real sincronizado quando existir, sem tornar GPS obrigatório para revisão.
4. Configurar e validar Firebase real com permissões/cotas/custos autorizados.
5. Validar codec para navegador e preparar H.264 se necessário. MP4 atual é
   mp4v e sem áudio; FFmpeg não foi encontrado no PATH verificado.
6. Antes de operação em escala: paginação e armazenamento de observações extensas,
   fila de processamento, retenção/backup, proteção de borda/rate limit, avaliação
   de segurança, recuperação de interrupções e desempenho no hardware embarcado.

Limites atuais explícitos: corpo 500 KB, até 400 candidatos por transação,
lista de 500 registros, até 100 revisões por ocorrência. Sem deduplicação entre
vídeos, compensação de câmera, PTS VFR exatos, inferência embarcada testada ou
severidade científica automatizada. Tokens do painel são voláteis, sem renovação
automática. Mapa depende de CDN/tiles e conectividade. Não houve validação de
reprodução de evidência real no navegador ou de upload para o Storage.

O escopo de software possível localmente foi integrado e testado. A validação
operacional permanece bloqueada pelos recursos, dados e serviços acima.

## Atualização de 16 de novembro de 2026

Este relatório registra a implementação anterior. O estado atual inclui Authentication e leitura do Firestore já validados, além de gravação/reimportação da fixture da Etapa 3 em coleções test_ reais. Foram executados 57 testes automatizados. Importação direta, auditoria e notebook atualizados estão documentados em [IMPORTACAO_E_TREINAMENTO.md](docs/IMPORTACAO_E_TREINAMENTO.md). Continuam pendentes treinamento/inferência reais. Nenhum resultado sintético foi apresentado como dano real.
