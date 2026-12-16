# Relatórios da demonstração: simulação local

[Resultados](resultados.json) gerados com fixtures do seller, passando diretamente
as consultas simuladas ao compositor do relato. Não houve pagamento x402,
inferência Bedrock ou criação de tarefa remota nesta rodada.

Os exemplos cobrem comparação musical, infantil para seis pessoas, zoológico da
Usipa para seis, biodiversidade gratuita para oito, infantil com deslocamento e
agenda sem programação no dia 25. A conclusão aparece primeiro quando há sessões
que atendem às restrições solicitadas. O filtro altera apenas o texto apresentado;
os dados completos das consultas continuam preservados.

Para vagas e preços sem deslocamento solicitado, o backend não exige uma chegada
nem um orçamento de ingresso que o usuário não informou. Para pedidos que exigem
trajeto, a chegada continua obrigatória e vinculada ao destino consultado. A
comparação musical usa preços de referência recebidos, sem confirmar vagas ou
preço final; limita-se às datas efetivamente consultadas.

O prompt também orienta o agente a executar consultas diretamente solicitadas
quando o teto permitir, sem pedir uma segunda autorização. A simulação do relato
não comprova a escolha de ferramentas ou adesão do modelo a essa instrução.
Não foram reescritas respostas de tarefas reais anteriores.

Validação: 382 testes Python aprovados, Ruff lint/formatação, mypy e hooks.
Os testes exercitam as conclusões,
restrições e preservação dos dados. O pacote foi regenerado para síntese e deploy
manual. A [validação da publicação](publicacao.json) confere hashes das Lambdas,
catálogos públicos e exigência de pagamento, sem efetuar compras.
