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
