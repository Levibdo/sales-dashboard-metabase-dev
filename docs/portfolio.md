# Dashboard comercial · material de apresentação

## Resumo profissional

Projeto de portfólio em engenharia de dados e BI que transforma um CSV fictício em um painel comercial local. O fluxo valida a consistência entre itens, pedidos e produtos, preserva a precisão monetária e permite reconciliar o painel com SQL independente. A base de demonstração tem 602 itens, 240 pedidos, oito produtos e três categorias em 2025.

## Para o currículo

**Dashboard comercial com Metabase | Projeto pessoal de dados**

Pipeline com Python, Pandas e PostgreSQL, modelagem dimensional e sete indicadores em SQL. Painel com filtros e provisionamento por API. Testes de idempotência, reconciliação e persistência com Docker Compose e GitHub Actions. Desenvolvimento assistido por ChatGPT e Codex.

## Texto sugerido para LinkedIn

Quanto vale uma compra quando o arquivo tem uma linha por produto vendido?

No meu projeto de portfólio, 602 linhas representam 240 pedidos. Dividir o faturamento pelo número de linhas daria R$ 52,34. Por pedido, o ticket é R$ 131,29. A diferença vem da unidade que escolhemos contar.

O projeto usa Python e Pandas para preparar dados fictícios, PostgreSQL para armazenar e consultar as vendas e Metabase para explorar os resultados. Um detalhe que vale demonstrar é o calendário. Na amostra de controle, março não tem vendas. A série mantém março com receita zero e mostra a variação de abril como indisponível porque a base de comparação é zero.

O desenvolvimento teve apoio do ChatGPT e do Codex. A documentação apresenta as decisões de modelagem e os testes que comparam o painel com consultas independentes. Os valores são de uma simulação educacional.

## Competências demonstradas pelo projeto

| Competência | Evidência para mostrar durante a entrevista |
|---|---|
| Qualidade de dados | [Extração e classificação](../src/source.py) com chaves textuais e rejeições rastreáveis |
| Engenharia de dados | [Carga transacional](../src/load.py), parâmetros SQL, rollback e reexecução |
| Modelagem dimensional | [Diagrama e cardinalidades](model.md), preço histórico e calendário contínuo |
| SQL analítico | [Série mensal](../sql/i05_monthly.sql) e [controle independente](../tests/control.sql) |
| BI e automação | [Painel](dashboard.md), filtros por item e [API](../dashboard.py) |
| Testes e operação | [CI](../.github/workflows/tests.yml), redes isoladas e [verificação de limpeza](../tests/lifecycle.sh) |

## Demonstração de dois minutos

Prepare o painel anual com os filtros limpos. Se a instalação estiver indisponível, identifique as [capturas](dashboard.md) como registros de uma execução anterior.

**0:00–0:20 · Problema.** Mostre um pedido com vários itens na tabela. “Cada linha registra um item. Para medir quanto cada compra vale, primeiro precisamos distinguir os itens dos pedidos.”

**0:20–0:45 · Caminho do dado.** Abra o [diagrama](../README.md#arquitetura-e-fluxo-de-dados). “O arquivo é fictício. A carga valida os campos e as relações entre as chaves. A fato conserva o preço da venda e o calendário cobre o ano inteiro. O Metabase consulta o modelo com acesso de leitura.”

**0:45–1:10 · Resultado.** Volte aos KPIs. “Os 602 itens representam 240 pedidos e 1.832 unidades. Dividindo R$ 31.510,15 por 240, chegamos ao ticket de R$ 131,29. O ranking também inclui o produto gratuito.”

**1:10–1:35 · Interação.** Selecione 1 a 28 de fevereiro. “O mês teve R$ 3.350,75 em vendas. A variação de +15,76% compara com janeiro, mesmo fora do intervalo exibido.” Limpe as datas e combine produto 001 com categoria 02. Mostre a diferença entre seleção vazia e venda gratuita.

**1:35–2:00 · Verificação.** “A consulta independente calcula o ticket pela média dos totais por pedido. A integração confere as respostas da API e a persistência após recriar os serviços. O projeto usa dados fictícios e um escritor por vez.” Explique a participação da IA e indique uma decisão que consiga justificar sem assistência.

## Dez perguntas técnicas de entrevista

1. **Qual é o grão da fato?** Um item de um pedido. A [chave composta](../sql/010_dimensions.sql) permite repetir o código do item em pedidos diferentes. Cada dimensão referenciada fornece uma linha por chave, evitando multiplicação nas junções.
2. **Por que o preço fica na fato?** O mesmo produto pode ser vendido por preços diferentes. A [sincronização](../sql/020_refresh.sql) grava o preço de cada venda para preservar o histórico.
3. **Como evitar arredondar um preço inválido?** A [validação](../src/source.py) verifica a representação textual antes da conversão para Decimal. Assim, 1.005 é rejeitado antes de o banco ajustar a escala para duas casas.
4. **O que acontece ao reenviar o CSV?** A [carga](../src/load.py) compara chaves e conteúdo na transação. Itens idênticos ficam inalterados. Divergências com o destino geram rejeições. Uma falha SQL antes da confirmação reverte as inserções.
5. **Por que não somar os pedidos das categorias?** Na [amostra](requirements.md), cada categoria aparece em quatro pedidos e dois pedidos são compartilhados. A [contagem distinta](../sql/i02_orders.sql) retorna seis pedidos no conjunto completo.
6. **Como o filtro altera o ticket?** A [consulta](../sql/i04_ticket.sql) usa apenas os valores dos itens selecionados e conta cada pedido restante uma vez. Em Papelaria, R$ 179,50 divididos por quatro produzem R$ 44,88 após arredondamento.
7. **Como interpretar março e abril na amostra?** A [série](../sql/i05_monthly.sql) inclui março mesmo sem itens. A queda sobre fevereiro é de 100%. Abril tem receita positiva e base zero, portanto sua variação é N/D. Um mês parcial também recebe N/D.
8. **Venda gratuita equivale a ausência de dados?** O produto 004 na amostra tem uma unidade e um pedido, ticket zero e posição no [ranking](../sql/i06_products.sql). Sem itens não há denominador e o ticket é N/D.
9. **Como reproduzir o painel sem duplicá-lo?** O [provisionador](../dashboard.py) identifica a coleção, a fonte e os objetos pelos marcadores. Na repetição, reutiliza IDs e reaplica as consultas. A [integração](../tests/verify_dashboard.py) compara os IDs. Uma interrupção entre chamadas pode exigir reexecução.
10. **Como saber se o painel bate com a origem?** O [controle](../tests/control.sql) agrupa itens por pedido, calcula a média e usa uma série de meses com LAG. A [verificação](../tests/verify_metabase.py) compara os resultados com a API. Como ambos partem de dados já carregados, testes separados validam a leitura do CSV.

## Participação e limites das evidências

O autor definiu o escopo, os critérios de aceite e as restrições. O ChatGPT apoiou a discussão dos requisitos e das explicações técnicas. O Codex apoiou a implementação de código, testes e documentação, com decisões e revisão sob responsabilidade do autor.

A automação e a CI demonstram apenas o comportamento coberto pelos testes. A demonstração pessoal e a avaliação conceitual devem ser confirmadas separadamente. Antes de compartilhar material, revise a autoria, as permissões de uso e a privacidade das informações.
