# Fontes e preparação dos dados

Pesquisa em 12/11/2026. Fontes localizadas; nenhum acervo completo foi baixado,
convertido ou dividido. As pastas estão vazias, exceto pelos marcadores.

## RDD2022

[Artigo dos autores](https://arxiv.org/abs/2209.08538): 47.420 imagens de seis
países e mais de 55 mil danos anotados. As categorias de referência são D00,
D10, D20 e D40. O conjunto tem diferenças entre países/câmeras; o inventário
dos XML deve registrar também rótulos adicionais eventualmente presentes.

A [página oficial de dados do desafio](https://crddc2022.sekilab.global/data/)
confirma D00=longitudinal, D10=transversal, D20=couro de jacaré e D40=buraco,
e informa que existem anotações de outras categorias. As imagens chinesas
incluem vistas superiores/oblíquas: revisar sua adequação ao cenário veicular.

[Distribuição oficial](https://github.com/sekilab/RoadDamageDetector#dataset):
links ZIP completos e por país; imagens JPG e caixas XML Pascal VOC no treino.
O teste oficial contém imagens sem anotações, portanto não serve para calcular
métricas locais supervisionadas. Criar validação e teste interno apenas com
dados rotulados reservados. O download completo não foi testado.

As imagens são CC BY-SA 4.0, segundo a seção License do repositório. Preservar
autoria, licença e indicação de alterações na distribuição de derivados. A
licença MIT do código do repositório não substitui a licença das imagens.
Citar Arya et al., RDD2022, Geoscience Data Journal, 2024, e o artigo vinculado.

## Cracks and Potholes in Road Images

[Mendeley Data V4](https://data.mendeley.com/datasets/t576ydh9v8/4), DOI
10.17632/t576ydh9v8.4, Passos et al. (2020). Licença CC BY 4.0: atribuir os
autores, referenciar a fonte/licença e identificar alterações. Disponível para
download na página; o acervo completo não foi baixado.

São 2.235 amostras brasileiras do DNIT, capturadas entre 2014 e 2017, com três
máscaras binárias PNG: via, rachadura e buraco. A orientação da rachadura não é
anotada. Não é um dataset YOLO de caixas.

O [repositório dos autores](https://github.com/biankatpas/Cracks-and-Potholes-in-Road-Images-Dataset)
documenta imagens de resolução mínima 1280×729. Uma
[amostra listada na fonte](https://github.com/biankatpas/Cracks-and-Potholes-in-Road-Images-Dataset/tree/master/Dataset/1007599_RS_386_386RS289112_28920)
contém `*_RAW.jpg`, `*_CRACK.png`, `*_POTHOLE.png` e `*_LANE.png`.
Seleção sem veículos/pessoas e foco em danos limitam a representatividade.

## Taxonomia fixa do MPU-VIASENSE

| ID YOLO | Categoria | RDD2022 | Conjunto brasileiro |
|---|---|---|---|
| 0 | buraco | D40 | POTHOLE, após converter/revisar caixas |
| 1 | rachadura_longitudinal | D00 | CRACK, exige reanotação da orientação |
| 2 | rachadura_transversal | D10 | CRACK, exige reanotação da orientação |

D20 (couro de jacaré) fica fora da taxonomia; não converter em longitudinal ou
transversal. LANE não é um dano. Não inferir orientação só pela proporção da
caixa: perspectiva, ramificações e rotação tornam essa heurística insuficiente.

## Procedimento antes de qualquer treinamento

1. Registrar versão, fonte, licença e checksums dos arquivos originais em
   `datasets/raw/rdd2022/` ou `datasets/raw/cracks_and_potholes/`.
2. Inventariar imagens, dimensões, classes e anotações; detectar corrupção e
   ausência de rótulos. Preservar os originais. O conversor VOC atual está em prepare_training.py; consultar PLANO_TREINAMENTO.md.
3. Converter XML para linhas YOLO `class_id x_center y_center width height`
   normalizadas em [0,1], conferindo a convenção de coordenadas, limites e áreas
   positivas. Conferir XML contra dimensões reais e revisar amostras sobrepostas.
4. Para máscaras, validar os valores de primeiro plano e usar componentes
   conectados/instâncias revisadas para propor caixas. Máscaras semânticas não
   separam necessariamente instâncias. Reanotar as rachaduras nas duas classes.
5. Na primeira versão, colocar imagens com rótulos não mapeados em quarentena
   para revisão; não apagá-los e tratar o dano visível como fundo por acidente.
   Imagens só com D20 não viram negativos automaticamente. Ausência de XML ou
   máscaras não comprova uma imagem negativa. Conferir todas as classes alvo
   presentes antes de admitir uma imagem como anotação completa.
6. Deduplicar por SHA-256 e revisar quase duplicatas por similaridade visual.
   Identificar sequência/rota/sessão de captura. Não usar o nome de cada frame
   como grupo. Se a origem da sequência for incerta, excluir da divisão ou
   agrupar conservadoramente por rota/sessão conhecida. Não há comprovação de
   ausência de vazamento apenas por nomes de arquivo ou hashes exatos.
7. Criar CSV `image_id,group_id,sha256` com valores reais e grupos revisados em
   `datasets/manifests/`. `manifest.example.csv` fornece apenas o cabeçalho.
   Executar o planejador descrito no README; a mesma sequência nunca atravessa
   splits. A proporção 70/15/15 é aproximada por grupos, não por imagens.
8. Inspecionar distribuição por classe, país e câmera em cada split; registrar
   a seed, o CSV e a revisão humana. O planejador não estratifica classes nem
   comprova os hashes: eles devem ser calculados a partir dos bytes das imagens.
9. Após conversão e auditoria, materializar pares com o mesmo nome-base em
   `viasense/images/{train,val,test}` e `viasense/labels/{train,val,test}`.
   Só negativos revisados recebem TXT vazio. Nunca usar o teste para ajustes.

Nenhum split real ou contagem de classes por split foi produzido nesta etapa.
O RDD2022 é o candidato inicial para as três classes. O conjunto brasileiro é
complementar, condicionado à revisão/reamostragem e reanotação.
