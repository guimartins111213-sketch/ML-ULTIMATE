# ML-ULTIMATE — regras do projeto

- Fonte de desenvolvimento única: mlu_central_fluxo. Não criar novas pastas de versão.
- Carreira real jamais é cenário de teste. Usar cópias temporárias isoladas e fixtures declaradamente fictícias.
- Não commitar saves, capturas, JSON de estado/diagnóstico/diário, logs, modelos, ambientes virtuais, credenciais ou backups.
- Preservar contratos congelados e a revisão 4; R15 em revisão, R16 e posteriores prévias até aprovação explícita de regras de aplicação. Não preencher ausências sem evidência.
- Qwen3:8b local, opt-in, máximo uma chamada por identidade de partida, sem retry; marcador durável antes da chamada e fallback determinístico. Nunca chamar em GET, F5, testes ou atualização.
- OCR real somente quando usuário importar capturas reais. Não pedir que dispute partidas para teste.
- Antes de mudar código, testar o contrato afetado; relatar o que passou, o que foi omitido e o que depende de Windows.
- Atualizador deve conferir manifesto e hashes, criar backup reversível e não alterar arquivos protegidos.
