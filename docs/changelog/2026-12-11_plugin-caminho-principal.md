# 2026-12-11 — Plugin como caminho principal; `uvx` para Cursor e outros agentes

## Mudança

- READMEs (pt e en): a instalação recomendada no Claude passa a ser o plugin `konecty-crm`, com o passo de ligar a
  atualização automática do marketplace (no Claude Code ela vem desligada para marketplaces de terceiros).
- O instalador `uvx` fica documentado como o caminho para agentes sem marketplace de plugin: Cursor e agentes que
  leem `.agents/skills` (`--engine cursor|agents`). Ele copia arquivos e só atualiza com `update`.
- A tabela de comandos do instalador deixa de citar o login OTP, removido na 0.3.0 (`configure` só guarda a URL).

## Por quê

O plugin se atualiza sozinho; a cópia do `uvx`, não. Decisão do Leonardo em 11/12/2026.
