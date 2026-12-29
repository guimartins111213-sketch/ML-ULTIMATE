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

Feche a Central existente. No Windows, abra **ATUALIZAR_E_ABRIR.cmd** na cópia do Git e selecione a raiz do laboratório que contém `career_state.json`. Após verificar a instalação, o programa abre a Central no navegador. Para atualizar apenas pelo terminal, execute `py -3 tools/atualizar_lab.py "CAMINHO_DA_RAIZ_DO_LAB"`. O atualizador recusa versões desconhecidas, verifica a projeção antes/depois e preserva os dados. Não executa OCR ou Ollama. Rollback: mesmo comando com `--rollback`. O backup deste ciclo fica em `mlu_central_fluxo/.ciclo_rollback.json`, separado de backups anteriores.

O novo ciclo ainda é sandbox; não aplica partidas ao motor nem altera os indicadores oficiais.
