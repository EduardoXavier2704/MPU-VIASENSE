# Prioridades registradas em 27/11/2026

Prioridade atual: concluir o fluxo funcional de vídeo real, importação, evidência visual e revisão humana no Firestore.

## Evidência para avaliação

O detalhe consulta uma imagem por API autenticada. O servidor localiza o relatório concluído correspondente ao vídeo, modelo e observação, recupera o frame com maior confiança do candidato e desenha sua caixa. Não exige reimportar ocorrências existentes. Não representa confirmação do dano.

Manter os vídeos na pasta `videos/` e os relatórios em `resultados/video_*/deteccoes.json`. A evidência local depende deste computador; em uma implantação remota será necessário publicar imagens no Storage com acesso controlado. Não há upload automático neste fluxo.

## Localização real — pendente

Associar GPS verdadeiro ao momento de captura: trilha GPS sincronizada, telemetria ou associação manual com origem e autoria registradas. GPS do computador durante a revisão não indica onde o vídeo foi gravado. Sem dados verificáveis, manter sem localização. Não inferir coordenadas apenas pelo nome Recife ou pelas imagens.

## Interface — para etapa posterior

Refinar visual, navegação, organização das ações e textos para pessoas novas. Separar importação, lista, detalhe e histórico; facilitar encontrar a evidência e registrar decisões. Usuária pediu foco no funcionamento antes do refinamento visual.

## IA — experimental

Treinamento real de 50 épocas; mAP50 de validação 18,9%. Revisão de rótulos ainda preliminar, teste reservado. Consolidar observações não garante identidade física única de cada dano. Não apresentar gravidade automática ou GPS inventado.


## Painel administrativo — atualização 27/11/2026

Implementadas seções navegáveis de Monitoramento, Ocorrências, Histórico, Perfil e Configurações. Cards abrem diálogo com explicação e até dez registros da categoria; a consulta de candidatos respeita filtros, os outros cards consultam a origem inteira. Histórico lista decisões persistidas, sem inventar eventos. Preferência de texto é local ao navegador.

Monitoramento envia vídeo binário autenticado para `/api/v1/analysis` (revisor/admin), limitado a 50 MB, 30 segundos e 1.800 frames. Uma análise por vez, processamento local pela CPU e pelo detector existente. O andamento é consultado por ID vinculado ao usuário. Estado dos trabalhos é temporário e se perde ao reiniciar o servidor; vídeos e relatórios concluídos ficam no disco. Não oferece percentual fictício. Não importa automaticamente; ao concluir, o usuário pode baixar JSON ou confirmar FPS constante para importar candidatos. MOV inconsistente pode ser rejeitado; preparar trecho MP4 CFR quando necessário. Para apresentação, utilizar resultados já processados se a CPU estiver lenta.

Cadastro em `/api/v1/admin/users` exige papel admin existente e cria somente contas viewer/reviewer no Firebase. Não promove a conta atual nem oferece autoinscrição com privilégios. O formulário fica bloqueado para revisores. Tela de administração não implica que todo usuário tenha a permissão admin. Não foram criadas contas durante a implementação.

Validação: testes de autenticação, permissão de cadastro, isolamento de trabalhos por usuário e gravação do upload com nome aleatório; regressões de importação, revisão e fotos; JavaScript e estrutura HTML. A prévia visual por navegador não respondeu nesta sessão. O upload pela nova interface ainda requer uma verificação manual de ponta a ponta; o processamento real anterior do trecho de Recife continua válido.
