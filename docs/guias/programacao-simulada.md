# Programação fictícia: 20 a 26/12/2026

Esta é uma base de demonstração, não a agenda real dos locais. Datas, atividades,
sessões, durações, preços e vagas abaixo são fictícios. Consulta não reserva
nem vende ingresso. Preços por pessoa em **BRL**; taxas x402 em **USDC de teste**
são separadas (agenda 0,01; bilheteria 0,03; mobilidade 0,02).

## Base e consulta

A fonte é [seller/catalogos/programacao.py](../../seller/catalogos/programacao.py),
compartilhada pela agenda e pela bilheteria. Não existe tabela DynamoDB de eventos:
o DynamoDB guarda tarefas, histórico e orçamento do buyer. A programação é
empacotada com o seller; não há migração ou comando de seed de banco remoto.

- `GET /agenda/cotacoes?data=2026-12-20`: horários, durações e preços de referência,
  sem vagas ou preços finais.
- `GET /bilheteria/cotacoes?data=2026-12-20`: mesmos eventos, com preço final e vagas.
- Cada sessão tem identificador que inclui local, data e horário.
- Em 25/12, ambos retornam `sessoes: []`. Outras datas sem cadastro também.
  O agente informa ausência de programação cadastrada, sem afirmar fechamento.
- O cenário de 14/12/2026 (infantil, 14h30 e 16h30) permanece explicitamente
  cadastrado para os exemplos anteriores. Não é replicado para qualquer data.
- O catálogo gratuito contém a Usipa (`usipa`). Parque Ipanema continua como
  passeio livre gratuito, sem ingresso ou duração obrigatória: o visitante
  informa quanto tempo quer ficar. Não há sessões de bilheteria para o parque.
- Entrada gratuita não implica vagas ilimitadas; disponibilidade exige bilheteria.
  As vagas são fixas na simulação e não diminuem ao consultar.

## Sessões cadastradas

Usiminas = Centro Cultural Usiminas; Aperam = Centro Cultural da Fundação Aperam
Acesita. Vagas correspondem às sessões na ordem apresentada. Onde a proposta não
fixava vagas, adotamos valores fictícios para completar o cadastro.

| Data | Local | Atividade simulada | Sessões | Minutos | Referência / final | Vagas |
|---|---|---|---|---:|---|---|
| 20/12 | Usiminas | Espetáculo infantil | 14h30 / 16h30 | 90 | R$30 / R$32 | 4 / 8 |
| 20/12 | Aperam | Exposição de fotografia regional | 10h / 14h | 45 | R$0 / R$0 | 10 / 12 |
| 20/12 | Usipa — CEBUS | Visita guiada ao zoológico | 9h / 11h | 90 | R$20 / R$22 | 5 / 12 |
| 21/12 | Usiminas | Apresentação de música brasileira | 18h / 20h | 120 | R$45 / R$48 | 0 / 10 |
| 21/12 | Aperam | Espetáculo de dança | 16h / 19h | 60 | R$20 / R$22 | 6 / 12 |
| 21/12 | Usipa | Mostra de tecnologia e inovação, inspirada na Expo Usipa | 14h / 16h | 90 | R$0 / R$0 | 0 / 20 |
| 22/12 | Usiminas | Peça de teatro | 15h / 19h | 75 | R$35 / R$38 | 6 / 12 |
| 22/12 | Aperam | Oficina de artes para famílias | 10h / 14h | 90 | R$15 / R$15 | 3 / 8 |
| 22/12 | Usipa — CEBUS | Visita educativa sobre conservação da fauna | 9h30 / 14h | 120 | R$25 / R$28 | 4 / 10 |
| 23/12 | Usiminas | Sessão de cinema infantil | 14h / 17h | 100 | R$18 / R$20 | 6 / 12 |
| 23/12 | Aperam | Apresentação musical acústica | 18h30 / 20h | 75 | R$25 / R$28 | 6 / 12 |
| 23/12 | Usipa | Oficina de tecnologia e sustentabilidade, inspirada na Expo Usipa | 10h / 15h | 60 | R$10 / R$12 | 6 / 12 |
| 24/12 | Usiminas | Contação de histórias | 10h / 14h | 45 | R$0 / R$0 | 6 / 10 |
| 24/12 | Aperam | Apresentação de coral | 11h / 15h | 60 | R$0 / R$0 | 8 / 12 |
| 24/12 | Usipa — CEBUS | Oficina educativa sobre biodiversidade | 9h / 11h | 60 | R$0 / R$0 | 6 / 10 |
| 25/12 | Os três locais | Sem programação cadastrada | — | — | — | — |
| 26/12 | Usiminas | Musical para toda a família | 15h / 18h | 105 | R$40 / R$44 | 6 / 12 |
| 26/12 | Aperam | Espetáculo de comédia | 17h / 20h | 80 | R$30 / R$33 | 6 / 12 |
| 26/12 | Usipa | Expedição de natureza e história, inspirada em visitas educativas | 9h / 13h | 120 | R$25 / R$28 | 8 / 4 |

## Mobilidade e cenários

Novos trajetos da Usipa, nos dois sentidos, em minutos **simulados**:

| Outro local | Carro | Ônibus | A pé | Bicicleta |
|---|---:|---:|---:|---:|
| Centro Cultural Usiminas | 15 | 30 | 60 | 25 |
| Centro Cultural Aperam | 35 | 65 | 140 | 55 |
| Parque Ipanema | 20 | 40 | 80 | 30 |

Permanecem os trajetos anteriores. No pico (7h–9h e 17h–19h, horário de São Paulo),
somam-se 15 minutos de carro ou 20 de ônibus. Caminhada e bicicleta não têm esse
acréscimo. O catálogo de ofertas publica os pares cobertos; não se presume
cobertura para os demais locais. Cada consulta cobre um par, saída e meio.

Exemplos para testar:

- Música em 21 ou 23/12, até R$30 por pessoa: a opção acústica de 23/12 cabe;
  a música brasileira de 21/12 custa R$48 finais.
- Seis pessoas no infantil de 20/12: somente 16h30 comporta o grupo.
  No zoológico da mesma data, somente 11h comporta seis.
- Oito pessoas na oficina de 22/12: somente 14h comporta o grupo.
- Atividade gratuita para oito em 24/12: conferir vagas; por exemplo,
  biodiversidade às 9h tem seis vagas, às 11h tem dez.
- Musical das 15h em 26/12 termina às 16h45. De carro, os 40 minutos até
  Aperam levam à chegada às 17h25: não permite a comédia das 17h.
- Expedição da Usipa às 13h termina às 15h: não permite chegar ao musical
  das 15h em outro local. A expedição das 9h termina às 11h.

Para pedidos explícitos de ouvir/escutar música com um limite em BRL por pessoa
ou ingresso, o relatório compara os preços de referência das agendas confirmadas,
agrupa horários da mesma atividade e destaca quais opções cabem no limite.
Atividades sem relação com música não entram nessa comparação. O cálculo usa os
preços recebidos, não uma resposta fixa para 21 e 23/12. A conclusão se limita às
datas efetivamente consultadas: não inventa a programação de datas que faltarem.
Não confirma vagas, preço final ou deslocamento. Sem interesse ou limite explícito
inequívoco, ou com consultas de outro tipo, mantém o relatório geral.

O relatório filtra os locais mencionados no pedido atual e identifica atividade
e local de cada sessão. Para pedidos somente de vagas/preços, conclui sem exigir
trajeto ou orçamento de ingressos não solicitado. Para pedidos que dependem de
chegada, continua exigindo a mobilidade necessária. Uma chegada verificada
para um local não confirma chegada aos outros. Esses exemplos não constituem
nova evidência de execução com o modelo ou de pagamento na rede.

## Referências reais usadas como inspiração

- [Conhecendo os Xerimbabos — Instituto Usiminas](https://www.institutousiminas.com/programacao/conhecendo-os-xerimbabos/): visitas orientadas e educação ambiental no CEBUS.
- [Expedição Usipa — Visite Museus](https://visite.museus.gov.br/20a-primavera-dos-museus/expedicao-usipa-conectando-historia-natureza-e-educacao-2/): visita educativa de natureza e história.
- [Expo Usipa, edição de 2026](https://expousipa.com/36a-expo-usipa-encerra-edicao-com-crescimento-de-publico-fortalecimento-dos-negocios-e-publico-cada-vez-mais-qualificado/): feira realizada em julho. As atividades fictícias de dezembro inspiradas nela não representam uma edição real.

## Publicação e atualização

Programação publicada na stack de execução AWS em 16/12/2026. Consulte a
[verificação desta rodada](../evidencias/programacao/2026-12-16/README.md) para
os checks locais e o alcance da validação remota, sem pagamentos ou inferências.

Edite a fonte compartilhada e execute os checks Python do
[AGENTS.md](../../AGENTS.md). Para uso local do seller, reinicie o servidor ou
reconstrua o serviço Docker. Para o worker AWS enxergar os novos dados, é preciso
publicar o seller remoto: mudar apenas o seller do Compose não basta.

Gere o pacote Lambda, execute `cdk synth --no-lookups`, revise o diff e siga o
[deploy manual](execucao-remota.md#deploy-manual). Sem publicação, o backend AWS
continua com a programação anterior. Não execute compras ou inferências como
parte dos checks locais; preserve as evidências históricas e registre novas
rodadas em diretórios próprios.
