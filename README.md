# ML-ULTIMATE

Base única de desenvolvimento do aplicativo complementar de carreira. Esta versão conserva o motor oficial congelado e integra importação de prévias, bastidores, metas, coletiva, imprensa e histórico narrativo com editorial opcional Qwen3:8b.

## Estrutura

- `mlu_central_fluxo/`: código, frontend, contratos e testes.
- `tools/atualizar_lab.py`: atualiza uma instalação CARREIRA_BASE já verificada (mesma pasta; backup e rollback).
- `tools/manifest_base.json`: manifesto de origem, apenas hashes.

O Git não contém as capturas, diário, save, OCR real, dados de referência nem fontes binárias. Uma cópia Git isolada não é uma carreira jogável: use a instalação existente. Não copie os arquivos manualmente por cima do laboratório.

## Testes sem PC ou Ollama

```
python -B mlu_central_fluxo/tests/test_career_cycle.py -v
```

Os testes de regressão completos exigem os arquivos locais já existentes da base anterior. Rodá-los em cópia temporária de desenvolvimento, nunca na carreira oficial. O manifesto mantém os hashes exatos desses arquivos e recusa dados divergentes.

## Instalação (quando estiver disponível o Windows)

Feche a Central existente. No Windows, abra **ATUALIZAR_E_ABRIR.cmd** na cópia do Git e selecione a raiz do laboratório que contém `career_state.json`. Após verificar a instalação, o programa abre a Central no navegador. Para atualizar apenas pelo terminal, execute `py -3 tools/atualizar_lab.py "CAMINHO_DA_RAIZ_DO_LAB"`. O atualizador recusa versões desconhecidas, verifica a projeção antes/depois e preserva os dados. Não executa OCR ou Ollama. Rollback: mesmo comando com `--rollback`. O backup deste ciclo fica em `mlu_central_fluxo/.ciclo_rollback_<hash>.json`. O rollback restaura a origem imediatamente anterior reconhecida; backups antigos permanecem disponíveis.

O novo ciclo ainda é sandbox; não aplica partidas ao motor nem altera os indicadores oficiais.

## Hub no celular

[Abrir a demonstração privada](https://ml-ultimate-central-demo.steepblock32.chatgpt.site). A demonstração usa clubes fictícios. Em Bastidores, escolha uma prioridade, carregue o próximo resultado de exemplo e acompanhe a avaliação. Na Imprensa, publique uma resposta e reveja a coletiva no Histórico.

### Continuidade do desenvolvimento

A demonstração publicada corresponde ao commit de hospedagem `332d9d53cee06bebbe82d172910eb63ed54374ce`. Para reproduzir os mesmos oito arquivos, execute `python tools/build_demo.py dist`. A capa, a ordenação do feed e o motor de acontecimentos são compartilhados com a Central. As partidas fictícias e o armazenamento do navegador ficam isolados na demonstração.

A Central exibe a última prévia com captura, reúne as reações na categoria Torcida e organiza os eventos por data e identidade. No OCR, números separados e nomes de clubes com sufixos exigem revisão. Verificação desta retomada: cinco testes de recuperação numérica e comparação dos oito arquivos com a versão hospedada. A coletiva, a meta defensiva e a recarga do histórico foram verificadas no navegador no ciclo anterior.

### Ciclo seguinte — atualização incremental e Hub

- O atualizador aceita os manifestos CARREIRA_BASE e CARREIRA_CICLO dos commits `712c31a` e `f420497`, além do destino exato. Verifica os hashes antes da instalação e cria backup por destino, preservando backups anteriores.
- A Central acompanha a classificação da última prévia, deixando os campos indisponíveis em branco. O histórico recente inclui as novas rodadas e abre diretamente o lote. As notícias de novas partidas exibem a captura das estatísticas finais.
- Testes em cópias descartáveis das duas origens CARREIRA_CICLO: atualização, repetição, rollback, reinstalação e recusa de arquivo alterado. Teste HTTP de continuidade com duas inicializações JS em DOM mínimo e teste de rotas/frontend passaram. Zero OCR, zero Ollama e nenhum acesso à carreira oficial.
- Repetição local: `python -B tools/test_atualizacao_incremental.py CAMINHO_DA_CENTRAL_ANTERIOR` (exige uma cópia completa da origem); `python -B mlu_central_fluxo/tests/test_continuity_http.py`; `node mlu_central_fluxo/tests/test_frontend.cjs`.
- A demonstração hospedada continua na versão publicada anteriormente.

Próxima prioridade: melhorar a variedade e a continuidade das manchetes e reações a partir do histórico de resultados e da meta narrativa, mantendo o contrato editorial determinístico e a opção de uma chamada local ao Qwen por partida.

### Ciclo editorial — contexto e continuidade

- Projeção determinística compartilhada em `web/matchday.js`: manchetes, torcida e uma pergunta por partida usam placar, adversário, mando, recorte de resultados disponíveis, reencontro conhecido e avaliação das metas realmente registradas. O histórico narrativo pode lembrar uma coletiva anterior; não atribui falas fictícias a pessoas reais. Sem expectativa canônica, não pressupõe favoritismo ou posição futura.
- Central/Imprensa/Histórico recebem a mesma identidade editorial por partida; a coletiva pendente aparece na linha do tempo e é substituída pela declaração publicada. Seleções Qwen aceitas continuam disponíveis como enfoque separado, sem alterações no contrato, nos registros ou no limite de chamadas. Conteúdo local aparece mesmo se o editorial do modelo estiver pendente.
- O atualizador reconhece também a origem `214531f`. Testes: `node mlu_central_fluxo/tests/test_editorial_context.cjs`, HTTP de continuidade, frontend e atualização incremental em cópia descartável. Sem acesso à carreira oficial, sem OCR/Ollama. A demonstração publicada não foi alterada.
- Limites: perguntas antigas que não gravavam seu texto exato continuam com a resposta intacta; a pauta atual é explicitamente identificada. Validação visual real e Windows pendentes.

Próxima prioridade: ampliar os acontecimentos e seus efeitos narrativos a partir dos compromissos registrados, com revisão visual do Hub no celular.

### Ciclo de compromissos e consequências — após bd47559

- O catálogo conserva os IDs, critérios antigos e diário V2. Novas escolhas opcionais acompanham 2–3 resultados disponíveis (defesa, vitória e estabilidade), sem avançar partidas por clique ou relógio. Progresso e avaliação final reaparecem após recarga; falhas reabrem a pauta, com gravidade limitada a 3, meia-vida e expiração existentes.
- Dois resultados distintos com metas descumpridas em até 21 dias podem abrir uma cobrança fictícia da diretoria. Intervalo mínimo de 21 dias, resolução após meta cumprida ou perda de relevância após 14 dias. Não pressupõe demissão, reunião real ou mudança no PES.
- Indicadores simulados separados dos oficiais: deltas de avaliações comprovadas, meia-vida de 10 dias de carreira (pressão adicional da diretoria: 7), limite ±0,75 por dimensão e projeção limitada a −5/+5. As regras e magnitudes são propostas de sandbox, não calibradas por dados reais. Nenhuma escrita no estado oficial.
- Hub, Imprensa, Bastidores e Histórico mostram compromissos, progresso/avaliação, pressão fictícia e respectivos efeitos. O replay é derivado do diário existente, sem novo formato nem divergência de servidor. A narrativa editorial considera a janela de avaliação.
- Testes focados: `node mlu_central_fluxo/tests/test_commitments.cjs`, storylets, contexto editorial, continuidade HTTP com duas inicializações JS e atualização/rollback da origem `bd47559` em cópia descartável. Sem OCR/Ollama, sem edição da carreira oficial, sem republicar a demonstração.
- Limites: o catálogo anterior continua com seus gatilhos originais para preservar decisões salvas. O novo acompanhamento da diretoria é uma consequência automática, não uma reunião interativa adicional. Validação visual e instalação Windows seguem pendentes.

Próximo ciclo: melhorar o Hub visual (cartões de acontecimentos, progresso e evidências), ampliar tipos de compromissos respeitando o diário e revisar a experiência móvel.

### Ciclo visual — Hub esportivo, após 7d8dbc4

- Central: última partida e classificação candidatas em destaque; revisões anteriores recolhidas, feed com evidências de estatísticas identificadas como capturas do jogo, não fotos de acontecimentos. Pautas, torcida, imprensa e diretoria com distinção visual.
- Componentes compartilhados em matchday: linha do tempo por data (identidades estáveis), metas por etapa, cinco indicadores com tendência entre evidências e delta sobre base, escala e rótulos simulados. Indicadores oficiais permanecem separados.
- Demonstração: Central, imprensa, torcida, bastidores e histórico usam o motor narrativo e editorial existente. Cinco resultados e clubes fictícios, persistência do navegador, imagem de estádio ilustrativa já utilizada; nenhum dado real da carreira. Build: `python tools/build_demo.py dist`. Teste de fluxo: `node demo/test_demo.cjs dist`.
- Testes locais: componentes visuais, compromissos, frontend, continuidade HTTP, atualização incremental e rollback de 7d8dbc4, fluxo de demonstração com recarga. Zero OCR, Ollama e gravações oficiais. Publicação da demonstração preparada; verificar resultado da implantação antes de dar aceite visual.
- Próxima prioridade: acabamento editorial e variedade de imagens/contextos, validar instalação Windows e integração real do OCR sem alterar o motor.

**Publicação do ciclo visual:** implantação privada confirmada com sucesso no mesmo [endereço da demonstração](https://ml-ultimate-central-demo.steepblock32.chatgpt.site), fonte hospedada `5994acf9cdd1f29f66679888cb46e5df0fb1a97a` (oito arquivos gerados pelo build). A validação visual autenticada ficou pendente porque o navegador remoto bloqueou o redirecionamento de login; teste funcional em DOM mínimo aprovado. Não houve mudança de audiência nem nova publicação.

### Ciclo editorial — após 9952872 / 44e3232

- Central seleciona até cinco destaques por relevância, recência, compromissos ativos e diversidade de categorias; evita repetir títulos e o mesmo assunto entre placar e análise ou entre acontecimento e reação. O feed completo continua na Imprensa.
- Imprensa e Central compartilham cartões com tratamento de partida, análise, coletiva (citação ou pergunta), torcida, diretoria, compromisso e bastidores. Escolha de capturas por assunto e disponibilidade: central, estatísticas, notas/MVP ou classificação; cenas simuladas não recebem falsas fotografias. Mercado tem estilo reservado, mas não aparece sem registro de origem.
- Testes: seleção editorial, componentes do Hub, continuidade HTTP/DOM mínimo, atualização incremental e rollback desde 44e3232 em laboratório descartável. Sem chamadas ao Ollama, sem alteração do motor ou dos dados da carreira, demonstração não republicada.
- Próxima prioridade: validar visualmente a interface e integrar registros reais de mercado/elenco com origem rastreável; depois acumular mudanças para uma nova publicação única.

### Ciclo mercado — após 5768a3b

- Nova seção Mercado: registro manual de evidências do PES em diário separado `mlu_sandbox_narrativa/mercado_v1.json`, escopo da carreira e revisão de arquivo para impedir sobrescrita entre abas. Estados de sondagem, proposta, negociação, recusa, acordo confirmado e movimentação efetiva; modalidade transferência/empréstimo e direção entrada/saída. Janela aberta explicitamente conferida é obrigatória para efetivar, nunca há chegada automática. Condição de jogo e elenco oficial não são inferidos.
- Central, Imprensa, Histórico e Bastidores consomem o diário: notícia com origem informada, reação fictícia contextual, acompanhamento por necessidade/importância e cobrança simulada da diretoria após sete dias observados ou valor superior ao orçamento informado. O encerramento remove a pendência; sem efeitos oficiais, sem previsão de datas ou valores. Destaques excluem etapas superadas, feed mantém histórico. Nenhuma informação antiga foi importada automaticamente.
- Testes focados: `python -B tests/test_market.py` (HTTP local, estados, duplicação, conflito, janela, proteção do diário C e estado oficial, UI em DOM mínimo), `python -B tests/test_continuity_http.py`, `node tests/test_editorial_highlights.cjs`. Zero chamadas Ollama, sem edição de fontes congeladas. Demonstração mantida.
- Limites/próximo: OCR de mercado ainda não integrado (os leitores atuais são de partida); registro exige transcrição e referência do print, não autentica a captura. A janela é declaração observada, não calendário automático. Reações e cobranças são projeções separadas sem alterar os cinco indicadores oficiais; validar interface no navegador e adicionar evidência/anexo e calendário confirmado de janelas numa próxima etapa, além de seguimento narrativo mais profundo.

### Ciclo elenco — após e50a70e

- Nova seção Elenco: diário protegido `mlu_sandbox_narrativa/elenco_v1.json` (escopo da carreira, histórico, revisão de arquivo e gravação atômica), separado do mercado, diário C e estado oficial. Transcrição do perfil/posição/importância, condição registrada (lesão, recuperação, suspensão, liberação, disponibilidade) e participação/nota vinculada a partida conhecida. Sem inferir ausência de quem não tem registro. Transferências/ empréstimos confirmados não garantem chegada; efetivação altera somente a projeção de vínculo, reinicia o recorte de participação e preserva observações anteriores. Impedimentos independentes, sem cura automática.
- Hub, Imprensa, Histórico e Bastidores compartilham notícias com origem, pauta de titularidade e pergunta fictícia após três observações sem titularidade de peça importante ou anteriormente titular (sem impedimento registrado), acompanhamento até nova titularidade/encerramento do vínculo, discussão simulada de concorrência por posição com titulares observados e pauta de reposição após saída efetiva quando não há outro perfil registrado na posição. Nunca presume conflito, satisfação real, carência comprovada ou escalação. Não altera indicadores oficiais.
- Testes específicos: `python -B tests/test_squad.py` (regras, HTTP, UI DOM mínimo, conflito, duplicação, origem, arquivos protegidos), `python -B tests/test_market.py`, `python -B tests/test_continuity_http.py`, `node tests/test_editorial_highlights.cjs`. Zero Ollama, sem republicação.
- Limites/próxima prioridade: transcrição com referência do print, sem OCR automático de elenco/lesões ou autenticação da evidência; falta classificação de disponibilidade por calendário e integração de respostas interativas específicas do jogador. Acompanhamento narrativo não altera o PES, condição atual, elenco completo ou cinco indicadores oficiais. Validar no navegador e ampliar importação de elenco e calendário real.

### Ciclo calendário e entrada complementar — após 161f72a

- Calendário: diário isolado `mlu_sandbox_narrativa/agenda_v1.json`, com identidade estável por competição/código, revisão, gravação atômica, atualização cronológica e deduplicação. Partidas adiadas permanecem sem nova data até confirmação; resultados existentes nunca são reaplicados. Vínculo explícito ou concordância de data/adversário/mando/competição quando disponível; discrepância de data é exibida. Janelas observadas aparecem também no Mercado; não autorizam chegada automaticamente. Central, Bastidores e Histórico consultam agenda/alterações sem avançar o relógio narrativo por datas futuras.
- Elenco: 11 notas do Inter da R15 aparecem diretamente a partir da transcrição visual existente com evidência verificada; para relatórios OCR de notas posteriores, somente candidatos concordantes e identificação do clube são exibidos automaticamente. Não inferem titularidade, participação ou disponibilidade.
- Entrada complementar: upload PNG/JPEG/WebP usa o adaptador OCR congelado com hash conferido em processo separado; original e leitura bruta ficam em `mlu_capturas_complementares` por SHA-256 (sem duplicar leitura). Data completa única com confiança ≥ 0,90 é candidata; seleção explícita de texto e origem preenche formulários de Agenda, Mercado e Elenco. Confirmação dos campos semânticos obrigatória até existir layout validado. Nenhuma gravação nos diários pelo OCR sozinho.
- Testes: `python -B tests/test_calendar_intake.py` (adiamento/remarcação, vínculo, janela, cache com leitor simulado sobre captura real R15, HTTP, interface DOM mínimo e proteção dos arquivos oficiais), `python -B tests/test_continuity_http.py`, `python -B tests/test_squad.py`, `python -B tests/test_market.py`, `node --check web/app.js`. Nenhuma chamada ao Ollama ou alteração de motor, estado oficial e publicação. Manifesto incremental anterior arquivado.
- Limitações: RapidOCR/ONNX/OpenCV não disponíveis no ambiente remoto deste ciclo; execução real do leitor complementar e assertividade do layout não validadas. Não foram encontradas capturas específicas de calendário, mercado ou disponibilidade no conjunto examinado. Ainda necessárias: calendário completo, antes/depois de adiamento, datas de janela, sondagem/proposta/acordo/efetivação, elenco com condição/lesão/suspensão e retorno; aproveitar capturas naturais, sem jogar ou simular para testar.
- Próxima prioridade: calibrar classificação e campos dos layouts reais, registrar somente candidatos confirmados automaticamente, e ligar agenda confirmada a compromissos narrativos sem deslocar o relógio de resultados nem alterar a carreira oficial.

### Ciclo de integração da experiência — após 3fc346d

- Central: próximo passo contextual depois da coletiva e das decisões narrativas existentes. Prioriza lote pendente, pauta complementar do clube ou preparação do compromisso registrado; não obriga preencher calendário para continuar jogando. Página de preparação reúne agenda, impedimentos registrados, chegada efetiva pendente, janela observada, metas anteriores e atalhos para importar resultado.
- Acompanhamento automático de pautas relevantes de mercado e episódios de titularidade/reposição do elenco, com escolhas contextuais do treinador. Uma intenção pré-jogo é criada somente para compromisso informado; remarcação e adiamento preservam sua identidade. Decisões ficam em `mlu_sandbox_narrativa/acompanhamento_v1.json`, com revisão, escopo, escrita atômica e deduplicação; diário narrativo V2 permanece intacto. Não há escolha automática pelo jogador nem mudança de escalação, disponibilidade ou indicador oficial.
- Imprensa e linha do tempo recebem as decisões e repercussões identificadas como ficção. Nova partida com evidência retoma a pendência de mercado/elenco ainda ativa, sem deduzir causalidade. Recusa/efetivação, titularidade observada ou fim de vínculo/impedimento registrado e resultado associado podem encerrar o acompanhamento conforme a fonte disponível; ausência de pauta, sozinha, não prova resolução. Data futura do calendário não avança o relógio; decisões usam a última data observada. Nenhum compromisso tático é considerado cumprido somente por um placar.
- Testes: `python -B tests/test_career_handoff.py` (HTTP, decisão UI e recarga, conflito/dedup, preparação, adiamento/remarcação, resultado sintético, encerramento de mercado e titularidade, imprensa/histórico, hashes dos arquivos oficiais e diário V2), `python -B tests/test_calendar_intake.py`, `python -B tests/test_continuity_http.py`, `python -B tests/test_squad.py`, `python -B tests/test_market.py`, `node tests/test_editorial_highlights.cjs`. DOM mínimo, não validação visual completa. Zero chamadas reais ao Ollama e sem publicação.
- Limites/próxima prioridade: importação de novas partidas continua dependendo de captura real e vínculo explícito de competição quando ambíguo; OCR complementar não ampliado. O novo diário complementa, não substitui, o motor narrativo congelado. Ampliar testes de fluxo em navegador/Windows e avançar na integração editorial de consequências persistentes, incluindo decisões ligadas às próximas coletivas, mantendo fatos separados de ficção.

### Ciclo de profundidade narrativa — após 1a71d57

- Conversas e entrevistas complementares automáticas em preparação/bastidores, com respostas livres de até 1000 caracteres ou opções explícitas; o diário de acompanhamento existente aceita respostas sem migrar decisões antigas. Pautas individuais de mercado/elenco e preparação ganharam pergunta e postura de interlocutor; cenas adicionais de diretoria, imprensa e torcida respondem ao recorte de resultados. Estilos são ficção editorial, não traços reais de pessoas.
- Novas cenas espontâneas a partir de evidências posteriores à R16, com intervalo mínimo de três resultados e nove dias da carreira, duas variantes por interlocutor, gravidade e meia-vida. Pauta não respondida perde prioridade após dois novos resultados ou duas meias-vidas observadas; não gera penalidade. Retomada por descumprimento ocorre uma vez por compromisso, sem crise automática.
- Meta explícita adicional de pelo menos uma vitória nas próximas duas evidências após a decisão: progresso, avaliação positiva/negativa, retomada contextual e memória da resposta anterior do mesmo interlocutor. Resposta livre sem meta não é interpretada como promessa nem classificada por sentimento. Próxima coletiva recupera declaração publicada imediatamente anterior (quando existente), sem inventar fala ou compromisso.
- Os cinco indicadores narrativos recebem efeito proporcional somente pela avaliação explícita dessa nova meta, meia-vida de 10 dias, contribuição adicional até ±0,30 e teto combinado original de ±0,75. Indicadores oficiais congelados. Notícias, linha do tempo e preparação recebem cenas/repercussões; respostas internas de diretoria ou jogador permanecem no histórico interno, não na Imprensa.
- Testes focados: `python -B tests/test_dialogue_depth.py` (dez partidas fictícias R17–R26, frequência, escolha livre por UI, recarga, memória, meta cumprida/não cumprida, reabertura única, expiração, efeito/decadência, privacidade, proteção do estado e diário V2), `python -B tests/test_career_handoff.py`, `python -B tests/test_continuity_http.py`, `node tests/test_commitments.cjs`, `node tests/test_editorial_context.cjs`, `node --check web/app.js`. Nenhuma chamada real ao Ollama e nenhuma republicação.
- Limites: validação em HTTP e DOM mínimo; ainda não testado visualmente no Windows. Não interpreta promessas em texto livre nem modela personalidade psicológica real; consequências da nova meta são somente narrativas e baseadas nas evidências disponíveis. Próxima prioridade: validar a jornada integrada no navegador, aprimorar a relação entre escolhas livres e objetivos explicitamente declarados e expandir metas avaliáveis somente quando houver dados confiáveis.

### Ciclo de inteligência narrativa e objetivos — após dbf3c07

- Interpretação determinística e conservadora de declarações livres: opinião, crítica, elogio, justificativa, intenção, promessa e compromisso, com tratamento de negação, condição, pergunta e fala relatada. Não converte abstrações em fatos nem atribui sentimento real. Em novas conversas espontâneas, a formulação explícita e isolada de vencer uma das próximas duas partidas reaproveita a meta já existente; demais promessas não criam objetivos automaticamente. A avaliação considera duas evidências posteriores, sem reabrir em cadeia.
- Memória pública do diário V2 validada pelo replay já existente, inclusive referências prefixo; próxima coletiva e interlocutor recorrente retomam categorias e posições anteriores. Respostas internas ficam no acompanhamento e não entram na Imprensa nem no contexto do Qwen. Contexto da chamada editorial v2 já existente recebe até quatro referências categóricas públicas anteriores ao resultado, sem texto livre, schema adicional de saída, tentativa extra ou retry. Fallback e contrato preservados.
- Central, Preparação e Bastidores exibem painel de avaliação simulada da diretoria: regularidade no recorte de até cinco resultados, comparação somente com expectativas pré-jogo confirmadas, orçamento por negociação quando informado (não saldo global), cumprimento das metas explícitas desta camada. Sinal limitado a ±0,30, ponderado pela recência da carreira, e tendência comparada ao recorte anterior. Não há objetivos oficiais de temporada registrados nas fontes atuais; nenhum título, acesso, alvo financeiro global ou estabilidade no cargo presumido. Nenhuma alteração dos cinco indicadores oficiais.
- Testes: `python -B tests/test_statement_objectives.py` (intenção, ambiguidades, promessa explícita, continuidade de quatro partidas fictícias, objetivos, memória V2 prefixo, privacidade, limite temporal e contrato), `python -B tests/test_career_cycle.py` (transporte simulado, tentativa única e fallback), `python -B tests/test_dialogue_depth.py`, `python -B tests/test_career_handoff.py`, `node --check web/app.js`. Sem chamadas reais ao Ollama. Manifesto anterior arquivado para atualização incremental.
- Limites: classificação lexical em português, não compreensão semântica plena; promessas não mensuráveis permanecem narrativas. O Qwen é seletor de pautas, não interpretador livre, e o novo contexto de entrada não foi validado contra o modelo local. Objetivos oficiais de temporada exigem fonte explícita ainda indisponível. Interface testada por DOM mínimo e HTTP, não visualmente no Windows. Próxima prioridade: teste de aceitação da beta em cópia isolada, confirmar jornada completa e calibrar a diversidade de respostas e a interpretação local sem mudar o contrato congelado.
