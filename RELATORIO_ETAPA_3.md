# MPU-VIASENSE — Etapa 3: processamento de vídeos

## Situação da entrega

Pipeline implementado e testes técnicos executados. A detecção real de danos
em vídeo NÃO foi validada: continuam ausentes checkpoint treinado, manifesto
correspondente, imagem real de validação e vídeo adequado de via urbana.
Nenhum peso genérico foi usado, baixado ou apresentado como detector de danos.

## 1. Verificação anterior à implementação

- Projeto encontrado em `Documents/ChatGPT/MPU - VIASENSE/MPU-VIASENSE`.
  O caminho direto `Documents/ChatGPT/MPU-VIASENSE` não existe nesta máquina.
- Estrutura, detector, configuração, requirements e documentação foram lidos.
- As pastas de modelos, vídeos e datasets continham somente marcadores.
- A configuração espera `buraco`, `rachadura_longitudinal` e
  `rachadura_transversal`, IDs 0, 1 e 2. Não há checkpoint para confirmar
  classes efetivamente reconhecidas por um modelo treinado.
- O verificador de ambiente executou com sucesso: Python isolado, importações,
  tensor CPU, NMS, OpenCV, classes e diretórios do YAML.
- A chamada ao detector de imagem foi bloqueada por modelo ausente. Uma nova
  tentativa posterior com PNG técnico existente também retornou código 2 pela
  mesma razão. Não houve inferência de imagem real de danos.

## 2. Arquivos criados e modificados

Criados:

- `inteligencia_artificial/processador_video.py`: pipeline e CLI de vídeos.
- `inteligencia_artificial/test_processador_video.py`: testes necessários de
  codecs, contratos, erros e exportação; contém o substituto somente de teste.
- `RELATORIO_ETAPA_3.md`: esta entrega e as evidências da verificação.

Modificados:

- `inteligencia_artificial/detector.py`: acrescentado `detect_frame()` para
  compartilhar a inferência com `detect_image()`, e retenção do manifesto já
  verificado para exportar proveniência sem carregar o modelo novamente.
- `inteligencia_artificial/config.py`: caminhos centrais de vídeos e resultados.
- `requirements.txt`: comentários atualizados para as Etapas 2 e 3; sem nova
  dependência, instalação ou alteração das versões.
- `README.md`: instruções, saídas, testes, limites e pré-requisitos da Etapa 3.

As pastas existentes foram reutilizadas. Sem alterações de arquitetura,
Firebase, geolocalização, painel, gravidade, treinamento, commits ou push.

## 3. Funcionamento e modelo

O pipeline aceita arquivo local, verifica existência, extensão, tamanho,
abertura, primeiro frame, FPS e dimensões. Abre o checkpoint uma única vez por
meio de `RoadDamageDetector`, que confere manifesto, hash, tarefa e classes.
Em produção não há modo de pular o detector nem fabricar resultados.

Todos os frames são processados na ordem de leitura; nenhuma amostragem ou
pulo de frames foi implementado. O detector recebe BGR em memória. As mesmas
caixas retornadas alimentam o desenho e o JSON. A saída MP4 recebe tipo do dano,
confiança e contador de frames; o JSON inclui parâmetros e proveniência.

Cada execução tem diretório exclusivo em `resultados/`. As observações são
gravadas incrementalmente. Recursos são liberados em `finally`; falhas normais
removem arquivos criados pela execução. Os nomes finais só são publicados após
fechar o encoder e reabrir/decodificar o MP4, conferindo todos os frames.
Não há sobrescrita de resultados existentes.

Modelo YOLO efetivamente utilizado: **nenhum**. O caminho padrão é
`inteligencia_artificial/modelos/viasense.pt`, ainda ausente. A versão da
biblioteca instalada é Ultralytics 8.4.211. A proposta YOLO11n da Etapa 2 é
apenas proposta de treinamento, não um artefato treinado disponível.

Cada item do JSON é uma observação em um frame, com `detection_id`, `video_id`,
índice base zero, número base um, tempo nominal, classe, confiança e caixa em
pixels. A identificação do vídeo também registra nome, caminho e metadados.
`unique_road_occurrences` é `null`. Quatro observações não significam quatro
buracos: não há rastreamento ou deduplicação entre frames.

## 4. Execução

Da raiz real do projeto, após fornecer o vídeo e pesos com manifesto válido:

```powershell
.\.venv\Scripts\python.exe -m inteligencia_artificial.processador_video videos/minha_via.mp4
```

`minha_via.mp4` é exemplo de nome; o arquivo não foi fornecido. Para outro
checkpoint confiável com manifesto correspondente:

```powershell
.\.venv\Scripts\python.exe -m inteligencia_artificial.processador_video videos/minha_via.mp4 --weights modelos/meu_modelo.pt
```

Os pesos relativos são resolvidos dentro de `inteligencia_artificial`.
Saídas bem-sucedidas: `resultados/video_<id>/marcado.mp4` e `deteccoes.json`.

Testes reproduzíveis:

```powershell
.\.venv\Scripts\python.exe -m inteligencia_artificial.check_environment
.\.venv\Scripts\python.exe -m unittest inteligencia_artificial.test_preparation inteligencia_artificial.test_processador_video -v
.\.venv\Scripts\python.exe -m pip check
```

## 5. Testes executados e resultados

| Verificação | Resultado efetivamente observado |
|---|---|
| Suíte anterior + testes de vídeo | 24 aprovados: 11 anteriores e 13 novos |
| MP4 sintético válido com codec real | Criado, lido e decodificado com OpenCV |
| Frames sequenciais | 6 processados e 6 reabertos na saída da amostra preservada |
| Desenho e JSON usando substituto de teste | 4 observações sintéticas nos frames 0, 1, 3 e 4 |
| Tempos, IDs, classes, confiança, caixas e vídeo de origem | Conferidos contra as respostas da fixture |
| Presença/ausência de caixa em cada frame | Conferida nos pixels do MP4 decodificado |
| JSON | Parseado e contagens comparadas aos registros |
| Entrada inexistente | Exceção esperada; CLI código 2 |
| Vídeo vazio e arquivo corrompido | Recusados; sem resultados finais |
| Falta de modelo em vídeo tecnicamente válido | CLI código 2; sem resultados reais |
| Falta de modelo em PNG técnico existente | CLI do detector código 2; sem inferência |
| Falha de inferência/encoder/reabertura | Tratadas; saídas parciais removidas |
| FPS inválido e contagem de entrada inconsistente | Recusados; captura liberada |
| Classes, confiança NaN ou caixas inválidas | Recusadas, sem exportação final |
| Duas execuções | Diretórios distintos, sem alterar a primeira saída |
| Arquivo de entrada | Hash inalterado após processamento técnico |
| `pip check` | `No broken requirements found.` |
| Compilação sintática e `--help` do CLI | Executados sem erro |
| Inferência de modelo YOLO treinado | **Bloqueada: modelo ausente, não aprovada como teste** |
| Identificação de danos em vídeo urbano real | **Não executada: vídeo e modelo ausentes** |

O substituto `SyntheticFixtureDetector` não executa YOLO. Ele gera caixas
determinísticas exclusivamente para testar software e I/O, usando
`unittest.mock`. A amostra técnica contém aviso visual, aviso em texto e
metadados que identificam sua origem sintética. Não demonstra capacidade de
reconhecer buracos ou rachaduras. Os testes temporários são removidos ao final;
somente a amostra técnica abaixo foi preservada.

## 6. Arquivos técnicos preservados

Diretório: `resultados/testes_tecnicos_etapa3_ac70887b0a/`.

- Entrada sintética: `SINTETICO_SEM_YOLO_SEM_VIA.mp4`.
- PNG de tentativa de chamada do detector: `IMAGEM_TECNICA_SEM_VIA.png`.
- MP4 técnico com marcações:
  `video_fbf068d94c944fbe8182d2ef28ab7ab0/marcado.mp4`.
- JSON técnico correspondente:
  `video_fbf068d94c944fbe8182d2ef28ab7ab0/deteccoes.json`.
- Evidências e erros esperados de CLI: `verification.json`.
- Aviso: `AVISO_TESTE_TECNICO.txt`.

Esses arquivos continuam ignorados pelo Git. **Nenhum vídeo/JSON de detecção
real de danos foi gerado.**

## 7. Limites e pendências

- Necessários: checkpoint treinado confiável, manifesto revisado, imagem real
  de validação e vídeo urbano adequado para a validação de ponta a ponta.
- Sem áudio no MP4 exportado. O codec é mp4v; a disponibilidade de reprodução
  depende do player. Não há promessa de H.264 ou compatibilidade em navegador.
- Tempos calculados por índice/FPS nominal, não PTS exatos. Para vídeos VFR,
  recodificar para FPS constante quando for preciso alinhamento temporal exato.
- Dimensões pares exigidas para evitar recorte implícito do encoder.
- A checagem de integridade é básica. EOF pode ser indistinguível de erro de
  decodificação no OpenCV. A contagem declarada é confrontada quando disponível;
  divergências são recusadas, inclusive as causadas por metadados incorretos.
  Sem contagem declarada, o JSON explicita que a quantidade não foi verificada.
- A verificação completa da saída exige mais uma leitura sequencial do MP4.
- Não há contagem de danos únicos, rastreamento, gravidade ou GPS.
- Queda abrupta do processo/sistema pode deixar arquivos parciais, apesar da
  limpeza prevista para exceções e interrupção normal.
- A primeira impressão do relatório técnico encontrou limitação de encoding do
  console Windows. Os artefatos já estavam gerados; o registro foi conferido e
  regravado em UTF-8, e as três chamadas de CLI foram repetidas com código 2.

Referências técnicas utilizadas:
[OpenCV VideoCapture](https://docs.opencv.org/4.x/d8/dfe/classcv_1_1VideoCapture.html),
[OpenCV VideoWriter](https://docs.opencv.org/4.x/dd/d9e/classcv_1_1VideoWriter.html) e
[Ultralytics Predict](https://docs.ultralytics.com/modes/predict/).

Aguardar validação desta entrega. A Etapa 4 não foi iniciada.
