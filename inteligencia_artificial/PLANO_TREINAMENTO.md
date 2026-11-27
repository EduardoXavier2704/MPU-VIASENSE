# Finalização da Etapa 2 — preparação para aprovação

## Estado real

Nenhum treinamento executado. Nenhum checkpoint ou métrica criado. O pipeline
da Etapa 3 não foi modificado. Não há dados rotulados reais materializados.
A conversão e a publicação de artefatos estão preparadas e testadas apenas nos
contratos possíveis sem treinamento. Não declarar a Etapa 2 concluída até
treinar, avaliar e executar o detector com pesos reais.

## Dados e estratégia

Base inicial: [RDD2022 oficial](https://github.com/sekilab/RoadDamageDetector),
JPG/XML Pascal VOC. O download direto do subconjunto Czech retornou HTTP 403
tanto na consulta web quanto na requisição HTTP local. Não foi baixado ZIP
algum. Obter os arquivos pelo repositório oficial/Figshare quando acessíveis,
registrando URL, versão, licença CC BY-SA 4.0 e checksums. Não usar espelho sem
confirmar proveniência. A seleção de um país pequeno é piloto de engenharia,
não demonstra generalização para vias brasileiras.

[Taxonomia do desafio](https://crddc2022.sekilab.global/data/):
D40→0 buraco, D00→1 rachadura_longitudinal, D10→2 rachadura_transversal.
D20 e rótulos extras não serão remapeados; revisar/quarentenar a imagem inteira.
O teste oficial não tem rótulos públicos para métricas locais: reservar teste
interno do material rotulado, sem ajustá-lo ao resultado do modelo.

[Cracks and Potholes V4](https://data.mendeley.com/datasets/t576ydh9v8/4):
máscaras PNG de via, rachadura e buraco, CC BY 4.0. Não fornece a orientação
das rachaduras. Não misturar diretamente ao treino das três classes; exige
reanotação e conversão/revisão de instâncias. Inicialmente usar como avaliação
externa qualitativa brasileira. Preservar atribuição Passos et al. (2020),
DOI 10.17632/t576ydh9v8.4. Detalhes em DATASETS.md.

## Preparação supervisionada implementada

`prepare_training.py` lê CSV revisado com cabeçalho
`image,annotation,group_id,split`. O arquivo `training_inventory.example.csv`
contém somente o cabeçalho; não há registros inventados. Caminhos de imagens
e XML são relativos à raiz raw fornecida; split deve ser train, val ou test.

Antes de preencher: inventariar dados reais, calcular duplicatas, revisar
quase duplicatas, identificar rotas/sessões/sequências e agrupar frames vizinhos.
O planejador `split_dataset.py` existente auxilia uma divisão aproximada
70/15/15 por grupos; transportar suas atribuições revisadas para este CSV.
Não dividir aleatoriamente frames próximos. Sem metadados confiáveis, agrupar
conservadoramente ou excluir as amostras da avaliação. A revisão humana é
obrigatória: hashes exatos não detectam todas as formas de vazamento.

O preparador confere hashes reais, grupos disjuntos, dimensões XML/imagem,
legibilidade, caixas e classes. Exige as três classes em cada split. Rejeita
negativos não revisados, objetos difficult, D20 e rótulos desconhecidos, sem
apagar objetos silenciosamente. O manifesto pode incluir a coluna opcional negative_reviewed, preenchida com true somente para negativos revisados. XML sem objetos só é aceito com essa marcação; rótulos desconhecidos continuam recusados. Avaliar falsos positivos em vias sem danos. Também exige destino novo.

Após conferir a convenção de coordenadas em amostras originais, executar:

```powershell
.\.venv\Scripts\python.exe -m inteligencia_artificial.prepare_training inteligencia_artificial/datasets/manifests/inventory_reviewed.csv inteligencia_artificial/datasets/raw/rdd2022 inteligencia_artificial/datasets/viasense_v1 --voc-origin 1
```

O comando acima é procedimento futuro, não foi executado com dados reais.
`--voc-origin 1` converte VOC inclusivo [xmin,ymin,xmax,ymax] em bordas zero-based
[xmin-1,ymin-1,xmax,ymax]; se a fonte usar bordas zero-based, selecionar 0 após
conferência. Não adivinhar por rótulos de um espelho.

Gera imagens/labels em train, val e test, `data.yaml` absoluto e
`preparation.json` com hashes das imagens/XML, grupos, splits e contagens de
objetos. A versão é SHA-256 do inventário. Revisar sobreposições de caixas e
distribuição por classe antes da aprovação. Erro de I/O após começar a copiar
pode deixar destino incompleto; não usar esse destino nem sobrescrevê-lo.

## Recursos observados e orçamento proposto

Intel Family 6 Model 76, 4 threads; RAM total 3,9 GiB, disponível 0,3 GiB na
medição; disco livre 36,3 GiB. PyTorch 2.9.1+cpu, CUDA False, build CUDA None.
`nvidia-smi` não localizado. Isso não prova ausência física de GPU, mas GPU
CUDA não está disponível neste ambiente. Não instalar CUDA nem trocar o
ambiente funcional nesta preparação.

Não recomendar iniciar 50 épocas com a memória disponível. Proposta de recursos
para planejamento, não requisito medido: outra máquina com RAM de 16 GiB e
GPU CUDA com 6–8 GiB de VRAM para YOLO11n/640, ajustando batch por teste real.
Em CPU, liberar memória e validar primeiro uma época/batch 1–2, só após
autorização. Não estimar horas ou precisão sem benchmark. Reservar disco para
ZIPs, originais, cópias convertidas e checkpoints; medir o subconjunto antes
de extrair o acervo multinacional completo.

Dependências existentes: Ultralytics 8.4.211, OpenCV 4.14.0.94, Torchvision
0.24.1+cpu, NumPy 2.5.4, PyYAML 6.0.3. Nenhuma dependência nova instalada.

## Configuração pronta para revisão, não executada

`training.proposed.yaml`: YOLO11n pretrained somente para inicialização de
transfer learning, 50 épocas, 640 pixels, batch 2, CPU, workers 0, seed 42,
deterministic True, cache False, amp False, patience 10. O novo YAML de dados
aponta ao destino versionado `viasense_v1`. O peso genérico não foi baixado e
nunca deve ser passado ao detector como modelo de danos pronto.

Depois de dados auditados, recursos definidos e autorização expressa:

```powershell
.\.venv\Scripts\yolo.exe detect train cfg=inteligencia_artificial/training.proposed.yaml
```

Se aprovado usar GPU em outra máquina, instalar a distribuição PyTorch CUDA
adequada em ambiente próprio e revisar device/batch/amp e caminhos. Não executar
o comando acima como simples teste da documentação: ele inicia treinamento.

## Validação, checkpoint e manifesto

O treinamento deve gerar `weights/best.pt`, `weights/last.pt`, `args.yaml` e
`results.csv` sob a execução em resultados/treinamento. Selecionar best pela
validação, não pelo teste. Avaliar precisão, recall e mAP50/mAP50-95 por classe,
matriz de confusão e falsos positivos/negativos. Métricas ainda inexistentes.

Depois de escolher limiares somente na validação, executar teste reservado:

```powershell
.\.venv\Scripts\yolo.exe detect val model=resultados/treinamento/viasense_baseline/weights/best.pt data=inteligencia_artificial/datasets/viasense_v1/data.yaml split=test project=resultados/avaliacao name=teste_reservado
```

O teste só deve ser executado após congelar a seleção. Inspecionar erros
visualmente e verificar falhas por país/câmera e classes. Não há limiar de
qualidade inventado; definir critérios de aceitação antes de ver o teste.

`publish_checkpoint.py` verifica histórico real, dataset vinculado, integridade
da preparação e classes/tarefa do checkpoint antes de copiar para modelos/.
Não sobrescreve um artefato existente. Usar apenas checkpoint confiável.

```powershell
.\.venv\Scripts\python.exe -m inteligencia_artificial.publish_checkpoint resultados/treinamento/viasense_baseline inteligencia_artificial/datasets/viasense_v1/preparation.json
```

Gera `viasense.pt` e `viasense.json`: task detect, classes exatas, training_run,
dataset_version e SHA-256 real. Não cria pesos nem métricas; existência de
arquivos de histórico não substitui avaliação humana nem comprova qualidade.
Interrupção de cópia pode deixar artefato incompleto; o detector recusará hash
incompatível ou manifesto ausente. Não foi executada publicação real.

## Imagem real reservada

Baixada do [repositório dos autores](https://github.com/biankatpas/Cracks-and-Potholes-in-Road-Images-Dataset)
para `datasets/raw/cracks_and_potholes/1007599_RS_386_386RS289112_28920_RAW.jpg`.
HTTP 200, 82.565 bytes, dimensões reais 1024×640; decodificada e inspecionada.
SHA-256: `1e7b7b1e269e07c4e6d41789511dafddd407085f7262ddb5e9fcd5a75b0aae75`.
Há rachaduras visíveis; a orientação e caixas de referência exigem revisão.
Não afirmar que ela contém as três classes. Mantê-la fora do treino. A dimensão
obtida difere da resolução mínima descrita na documentação upstream: registrar
a discrepância em vez de supor que todos os arquivos têm a mesma resolução.

Após publicar checkpoint validado:

```powershell
.\.venv\Scripts\python.exe -m inteligencia_artificial.detector inteligencia_artificial/datasets/raw/cracks_and_potholes/1007599_RS_386_386RS289112_28920_RAW.jpg
```

Uma imagem só não valida as três classes. Obter imagens independentes rotuladas
com cada categoria e depois validar vídeo real no pipeline da Etapa 3.

## Testes realizados e pendências

Fixtures sintéticas temporárias: conversão numérica VOC/YOLO, materialização
dos três splits com as três classes e proveniência passaram. Recusa de grupo
cruzado, imagem duplicada, D20 e publicação sem treinamento também passaram.
Nenhum dado sintético foi incorporado ao dataset final. Imagem real foi
decodificada e visualmente inspecionada; não foi executada inferência YOLO.

Pendências: obter RDD2022 apesar do 403, conferir licenças/proveniência,
construir e revisar manifesto, materializar/auditar dados reais, definir
hardware e critérios de aceitação e aprovar a execução. Só então treinar,
avaliar, publicar artefatos e testar imagem/vídeo reais. Não avançar para riscos.
