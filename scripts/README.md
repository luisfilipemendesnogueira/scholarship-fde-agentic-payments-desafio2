# Scripts de operação

Execute os comandos na raiz do repositório.

| Script | Uso |
|---|---|
| `avaliar_baseline.py` | Reproduz a baseline local dos quatro casos do KPI, sem chamadas AWS ou pagamentos. |
| `calcular_viabilidade.py` | Calcula receita, custos e equilíbrio na simulação Mainnet; `--salvar` registra os resultados localmente. |
| `empacotar_lambda.py` | Gera o ZIP Linux e verifica imports isolados antes do CDK synth/deploy. |
| `validar_remoto.py` | Executa os cenários básicos gratuito, zero, compra e bloqueio. Exige login Cognito. |
| `validar_bateria.py` | Planeja ou executa a bateria completa, seleciona cenários e retoma pedidos por identificador. |
| `tests/` | Testa o executor localmente com chamadas simuladas, sem usar o agente na AWS. |

Gerar o pacote:

```bash
uv run --locked python scripts/empacotar_lambda.py
```

Ver o plano da bateria, sem autenticar nem chamar a AWS:

```bash
uv run --locked python scripts/validar_bateria.py
```

Testar o executor localmente:

```bash
uv run --locked pytest scripts/tests -q
```

O [guia da bateria](../docs/guias/bateria-remota.md) explica login, custo,
seleção de casos e retomada. Execuções com `--executar` podem gerar custo AWS
e transferências de USDC de teste. Senha e token ficam somente em memória.
