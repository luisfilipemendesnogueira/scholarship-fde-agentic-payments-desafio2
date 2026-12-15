# Proteção da main e atualização de dependências

O [ruleset versionado](../../.github/rulesets/main.json) protege somente `main`.
Ele exige PR, branch atualizada com a base, checks aprovados e conversas de
revisão resolvidas. Impede exclusão e push forçado, sem exceções de bypass.
Como este projeto é individual, exige zero aprovações externas e não exige
CODEOWNERS nem aprovação de outra pessoa após o último push.

Os oito checks obrigatórios são os nomes dos jobs em
[qualidade e segurança](../../.github/workflows/pr.yml) e
[organização do PR](../../.github/workflows/pr-hygiene.yml):

- Frontend quality.
- Lint and formatting.
- Workflow security.
- Secret detection.
- Code security.
- Dependency review.
- Infrastructure security.
- PR title.

Eles devem vir do GitHub Actions, aplicação de ID `15368`. O check de tamanho
do PR permanece informativo e não é obrigatório: seu job não roda em PRs do
Dependabot. Ao renomear ou remover um job obrigatório, atualizar o ruleset
ativo antes de exigir o novo nome, evitando um check que nunca será enviado.

## Ativar o ruleset

Versionar o JSON não ativa a proteção no GitHub. Nenhum workflow publica ou
altera essas regras automaticamente. Uma conta administradora deve importar
o arquivo pela interface:

1. Abrir [Settings → Rulesets](https://github.com/luisfilipemendesnogueira/scholarship-fde-agentic-payments-desafio2/settings/rules).
2. Selecionar **New ruleset → Import a ruleset**.
3. Escolher `.github/rulesets/main.json` da pasta local deste projeto.
4. Conferir `main`, status **Active**, os oito checks e zero aprovações exigidas.
5. Clicar em **Create**.

Se já existir um ruleset para `main`, editar e comparar suas regras em vez de
importar outra cópia. A [página de regras públicas](https://github.com/luisfilipemendesnogueira/scholarship-fde-agentic-payments-desafio2/rules)
permite conferir se a proteção está ativa. Na verificação de 15/12/2026 que
antecedeu esta alteração, não havia ruleset ativo e `main` estava desprotegida.
Após a importação pelo proprietário, a API confirmou em 15/12/2026 o
[ruleset `main` ativo, ID 29624801](https://github.com/luisfilipemendesnogueira/scholarship-fde-agentic-payments-desafio2/rules/29624801).
O alvo é somente `refs/heads/main`, com os oito checks acima, branch atualizada,
zero aprovações exigidas e nenhuma exceção de bypass. Não importar outra cópia
nesse repositório; o procedimento acima serve para reproduzir a configuração.

Ao fazer merge, atualizar a branch se necessário e aguardar os checks. O autor
pode fazer merge do próprio PR, pois não há exigência de aprovação externa.
Se precisar alterar regras, uma conta administradora pode editar ou desativar
o ruleset em Settings; não é necessário criar uma exceção de push.

O [guia oficial de importação](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-rulesets/managing-rulesets-for-a-repository#importing-a-ruleset)
descreve o procedimento, e a [API de regras](https://docs.github.com/en/rest/repos/rules)
permite consultar as regras efetivas de uma branch.

## Dependabot do frontend

A [configuração](../../.github/dependabot.yml) inclui npm em `/frontend`, além
dos grupos existentes de Python e GitHub Actions. O npm é verificado nas
segundas-feiras às 06h de São Paulo, com limite de cinco PRs abertos. Atualizações
minor e patch são agrupadas; major ficam separadas. O cooldown é de sete dias
por padrão e quatorze para versões major.

A configuração passa a ser usada quando estiver na branch padrão. Dependabot
propõe alterações em `package.json` e `package-lock.json`; não os edite à mão.
Os PRs passam pelo check do frontend, que instala com `npm ci`, verifica tipos
e formatação, roda os testes em jsdom e constrói a aplicação. Não há merge
automático nem deploy AWS nessas atualizações.
