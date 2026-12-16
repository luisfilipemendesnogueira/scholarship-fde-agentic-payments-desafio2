# Programação fictícia de dezembro

Cadastro de 18 atividades e 36 sessões entre 20 e 26/12/2026, nos centros
culturais Usiminas e Aperam e na Usipa. Dia 25 sem programação cadastrada;
cenário de 14/12 preservado como cadastro explícito. Dados compartilhados pela
agenda e bilheteria, sem tabela de eventos no DynamoDB.

A [programação e as regras](../../../guias/programacao-simulada.md) documentam
preços, vagas, referências reais e mobilidade simulada. Os registros anteriores
não foram alterados.

## Verificação local

- Ruff lint e formatação aprovados.
- Mypy aprovado em 106 arquivos de fontes.
- Pytest: 361 testes aprovados; um aviso de depreciação do Mangum/event loop.
- Hooks dos arquivos alterados aprovados, incluindo verificação de segredos.
- Links locais dos documentos alterados conferidos.
- Pacote Lambda regenerado, imports isolados aprovados.
- `cdk synth --no-lookups` aprovado. Continuam os avisos existentes sobre MFA
  Cognito e configuração da força das referências entre stacks. Uma tentativa
  adicional de `cdk diff --strict` parou nesses avisos; o diff normal foi revisado.

Os testes cobrem seleção por data, ausência de cadastro, correspondência entre
fornecedores, preços e vagas, identificadores de sessão, trajetos da Usipa,
chegada ao musical/comédia e isolamento da chegada por destino no relatório.

## Verificação remota

O [registro JSON](validacao.json) confere o pacote publicado nas três Lambdas,
catálogos públicos e HTTP 402 sem pagamento. O conteúdo pago é exercitado nos
testes locais; não foi feita nova compra x402 nem inferência Bedrock nesta rodada.
A igualdade do hash comprova que as Lambdas recebem o pacote validado localmente.
