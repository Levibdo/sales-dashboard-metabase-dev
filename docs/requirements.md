# Dashboard Comercial com Metabase · contrato do MVP

## Problema e objetivo

Uma linha do arquivo representa um item. Contar linhas como pedidos infla o volume de compras e reduz o ticket médio. Além disso, omitir meses sem vendas pode fazer abril parecer uma continuação de fevereiro. O dashboard deverá permitir que a gestão comercial acompanhe vendas mensais e que analistas expliquem os totais por produto, categoria e pedido.

Este documento define o contrato e a [amostra fictícia de controle](../examples/sales.csv). Os serviços, o gerador de dados, as consultas e as visualizações implementam esse contrato.

## Escopo e requisitos funcionais

| ID | Resultado observável no MVP |
|---|---|
| RF01 | Ler um CSV fictício local com Python e Pandas, validar a estrutura e os itens e informar totais de lidos, rejeitados, duplicados e aceitos. |
| RF02 | Carregar itens aceitos no PostgreSQL de forma transacional e idempotente. Preservar o arquivo e identificar rejeições por registro lógico, campo e motivo. |
| RF03 | Relacionar cada item a um produto, uma categoria via produto e um dia do calendário. As junções devem preservar a quantidade de itens e o faturamento. |
| RF04 | Calcular em SQL os sete indicadores abaixo, com uma definição comum para a consulta de controle e o Metabase. |
| RF05 | Exibir em português cartões de faturamento, pedidos, unidades e ticket, série mensal com variação, ranking de produtos, barras por categoria e detalhe dos itens com valor calculado. |
| RF06 | Aplicar período, produto e categoria a todas as visualizações. Exibir o intervalo e os filtros ativos. Limpar os filtros restaura o período completo e todos os itens. |
| RF07 | Permitir conferir o resultado filtrado com os itens de origem e reproduzir o painel em instalação local limpa. |

**Limites.** Uma única moeda (BRL), pedidos concluídos e valores brutos. Sem cancelamentos, devoluções, descontos, frete, impostos adicionais, metas, custos, margem, conversão cambial ou dados de clientes. Atualização por lote, um escritor por vez. Sem tempo real ou publicação externa. A amostra reduzida cobre quatro meses. A futura base de demonstração de 12 meses deverá usar o mesmo contrato.

## Dicionário e granularidade

CSV UTF-8 com BOM opcional, separador vírgula, aspas duplas, aspas internas duplicadas, quebras LF ou CRLF. Cabeçalho obrigatório, único, nesta ordem.

```csv
order_id,item_id,order_date,product_id,product_name,category_id,category_name,quantity,unit_price
```

| Campo | Tipo lógico de destino | Significado e domínio |
|---|---|---|
| `order_id` | TEXT | Código do pedido. Pode se repetir entre itens do mesmo pedido. |
| `item_id` | TEXT | Código da linha dentro do pedido. Pode se repetir em pedidos diferentes. |
| `order_date` | DATE | Data civil do pedido em ISO AAAA-MM-DD, real, anos 0001 a 9999, sem hora. |
| `product_id` | TEXT | Código estável do produto vendido. |
| `product_name` | TEXT | Nome fictício de exibição do produto. |
| `category_id` | TEXT | Código da categoria à qual pertence o produto. |
| `category_name` | TEXT | Nome fictício de exibição da categoria. |
| `quantity` | INTEGER | Unidades do item, dígitos ASCII, de 1 a 2147483647. |
| `unit_price` | NUMERIC(12,2) | Preço por unidade em BRL, de 0 a 9999999999.99, dígitos ASCII e parte decimal opcional com ponto e uma ou duas casas. |

A chave é o par **(order_id, item_id)**. Um pedido tem um ou mais itens e uma só data. Um item referencia um produto e pode conter várias unidades. Um produto pode aparecer em vários itens, até no mesmo pedido. Cada produto tem um nome e uma categoria estáveis. Cada categoria tem um nome e pode reunir diversos produtos. Um dia pode ter zero ou muitos itens. Agrupar pelos códigos, usando os nomes apenas como rótulos. O preço é histórico do item e pode variar entre vendas.

## Qualidade e carga

1. **Estrutura.** Arquivo ausente, vazio, ilegível, codificação ou cabeçalho inválidos, linha em branco, aspas malformadas ou número incorreto de campos interrompem o lote sem gravação. Somente cabeçalho é um lote válido de zero itens. Numerar registros lógicos desde 1 após o cabeçalho.
2. **Campos.** Ler como texto, sem inferir nulos nem converter identificadores em números. Remover espaços e tabulações nas extremidades. Preservar caixa, espaços internos, zeros iniciais e o literal NA. Todos os campos são obrigatórios. Registrar ausência uma vez por campo e todos os demais erros aplicáveis. Contar cada item rejeitado apenas uma vez.
3. **Precisão.** Converter preço diretamente do texto para Decimal. Rejeitar negativos, vírgula decimal, agrupadores, expoentes, valores não finitos e excesso de escala, inclusive 1.005 e 1.000. Completar 2.5 como 2.50. Usar NUMERIC com capacidade suficiente para produtos e somas, sem ponto flutuante. Arredondar apenas a apresentação de divisões para duas casas, com empate afastado de zero. Nunca calcular variação com valores já arredondados.
4. **Consistência interna.** Comparar somente linhas válidas. Se o mesmo par de chaves tiver conteúdos normalizados e tipados divergentes, rejeitar todas as versões dessa chave. Entre as linhas restantes, verificar simultaneamente as dependências pedido → data, produto → nome e categoria, categoria → nome. Rejeitar todas as linhas dos grupos divergentes. Separar cópias idênticas restantes como duplicadas, mantendo a primeira origem.
5. **Destino.** Inserir itens novos consistentes com as entidades existentes. Manter uma chave já gravada com conteúdo idêntico. Rejeitar divergências com o destino, sem sobrescrever dados. Rejeições de negócio não impedem outras inserções válidas. Erro técnico antes do commit exige rollback integral. Se a confirmação for incerta, reconciliar por chave antes de afirmar sucesso.

Em lote concluído, lidos = aceitos + rejeitados + duplicados e aceitos = inseridos + inalterados. A análise usa cada item persistido uma única vez.

## Filtros, calendário e indicadores

O período usa datas inclusivas. O início não pode superar o fim. Produto e categoria aceitam um ou vários códigos. Combinar valores do mesmo filtro por união e filtros diferentes por interseção. Ausência de seleção significa todos. Filtrar **itens antes de agregar**. Em um pedido misto, apenas os itens selecionados entram no faturamento e o pedido conta uma vez se restar ao menos um item.

| ID | Indicador | Cálculo e apresentação |
|---|---|---|
| I01 | Faturamento | Soma de quantidade × preço unitário dos itens selecionados, em R$. |
| I02 | Pedidos | Quantidade de códigos de pedido distintos com item selecionado, inclusive gratuito. |
| I03 | Unidades | Soma das quantidades, inclusive unidades gratuitas. |
| I04 | Ticket médio | I01 ÷ I02, em R$ por pedido no recorte. Se I02 = 0, mostrar “N/D”. |
| I05 | Variação mensal do faturamento | 100 × (faturamento do mês − faturamento do mês anterior) ÷ faturamento do mês anterior. Exibir percentual com sinal e duas casas. |
| I06 | Ranking de produtos | Somar I01 por produto. Ordenar por faturamento decrescente e, em empate, código textual crescente. Posições sequenciais desde 1. Incluir produtos gratuitos com itens. |
| I07 | Faturamento por categoria | Somar I01 por categoria. Ordenar por valor decrescente e desempatar pelo código crescente. A soma deve reconciliar com I01. |

**Calendário.** A cobertura conhecida é declarada pelo conjunto de dados, independentemente dos filtros. Na amostra vai de 2025-01-01 a 2025-04-30, inclusive. Preservar todos os meses do intervalo coberto e selecionado, mesmo sem vendas. Não extrapolar ausência de dados fora da cobertura como venda zero.

**Variação.** Comparar com o mês civil imediatamente anterior completo, atravessando a virada do ano e mantendo os filtros de produto e categoria. Buscar a base mesmo fora do período visível se houver cobertura completa. Nunca pular meses sem vendas. Se o mês exibido for parcial, mostrar seus totais parciais e “N/D” para a variação. Se o mês anterior estiver ausente, incompleto ou tiver faturamento zero, mostrar “N/D”. Mês completo zerado após base positiva resulta em −100,00%.

**Sem correspondência.** Dentro da cobertura, retornar faturamento, pedidos e unidades iguais a zero, ticket “N/D”, detalhe e agrupamentos vazios com “Sem dados”. Manter a série contínua e aplicar a regra de variação. Um item gratuito tem unidades e pedido positivos e pode gerar ticket R$ 0,00. Não somar pedidos distintos de grupos que possam compartilhar um pedido nem tirar média simples dos tickets.

## Amostra de controle e cálculo independente

A [amostra](../examples/sales.csv) contém 11 itens válidos, 6 pedidos, 4 produtos e 2 categorias. Na primeira carga em base vazia devem ser 11 inseridos, zero rejeitados e zero duplicados. Na segunda, zero inseridos e 11 inalterados.

A conta por pedido abaixo usa centavos inteiros. A verificação alternativa agrupa as quantidades por produto e multiplica pelos preços decimais constantes desta amostra. Nenhuma depende das futuras consultas ou do painel.

| Pedido | Conta em centavos | Unidades | Total (R$) |
|---|---|---:|---:|
| 0001 | 2 × 1025 + 1500 | 3 | 35,50 |
| 0002 | 1950 + 1500 | 2 | 34,50 |
| 0003 | 4 × 1025 + 2 × 1950 | 6 | 80,00 |
| 0004 | 1500 | 1 | 15,00 |
| 0005 | 2 × 1025 + 2 × 1950 | 4 | 59,50 |
| 0006 | 3 × 1500 + 0 | 4 | 45,00 |
| **Total** | **26950 centavos** | **20** | **269,50** |

Ticket global = 269,50 ÷ 6 = **R$ 44,92** na apresentação.

| Posição | Produto | Unidades × preço (R$) | Faturamento (R$) |
|---:|---|---|---:|
| 1 | 002 · Estojo Brisa | 5 × 19,50 | 97,50 |
| 2 | 003 · Caneca Lua | 6 × 15,00 | 90,00 |
| 3 | 001 · Caderno Aurora | 8 × 10,25 | 82,00 |
| 4 | 004 · Porta-copo Sol | 1 × 0,00 | 0,00 |

| Mês | Itens | Pedidos | Unidades | Faturamento (R$) | Ticket (R$) | Variação |
|---|---:|---:|---:|---:|---:|---:|
| 2025-01 | 4 | 2 | 5 | 70,00 | 35,00 | N/D |
| 2025-02 | 3 | 2 | 7 | 95,00 | 47,50 | +35,71% |
| 2025-03 | 0 | 0 | 0 | 0,00 | N/D | −100,00% |
| 2025-04 | 4 | 2 | 8 | 104,50 | 52,25 | N/D |

| Recorte | Itens | Pedidos | Unidades | Faturamento (R$) | Ticket (R$) |
|---|---:|---:|---:|---:|---:|
| Categoria 01 · Papelaria | 6 | 4 | 13 | 179,50 | 44,88 |
| Categoria 02 · Casa | 5 | 4 | 7 | 90,00 | 22,50 |
| Produto 004 | 1 | 1 | 1 | 0,00 | 0,00 |
| Produto 001 e categoria 02 | 0 | 0 | 0 | 0,00 | N/D |
| 2025-01-01 a 2025-01-31 e categoria 01 | 2 | 2 | 3 | 40,00 | 20,00 |
| 2025-02-10 a 2025-02-10 | 2 | 1 | 6 | 80,00 | 80,00 |

Os pedidos 0001 e 0002 aparecem nas duas categorias. Por isso, 4 + 4 não representa o total de pedidos. Já os valores 179,50 + 90,00 reconciliam com 269,50.

## Requisitos não funcionais e aceite

- **RNF01 · Isolamento.** Docker Compose local, versões explícitas, PostgreSQL analítico separado dos metadados do Metabase, volumes e credenciais independentes. PostgreSQL sem portas no host. Metabase gratuito somente em loopback, com leitura exclusiva dos dados analíticos.
- **RNF02 · Privacidade.** Dados exclusivamente fictícios, segredos fora do Git, sem valores sensíveis em logs ou capturas. Consultas parametrizadas. Não alterar o PostgreSQL do host.
- **RNF03 · Reprodução.** Documentar execução em Linux Mint 22.2. Testar com dados e volumes isolados. Usar GitHub Actions para as verificações automatizáveis e registrar separadamente a conferência visual no navegador.

**Aceite do contrato.** Conferir o CSV, o cabeçalho, as chaves, as cardinalidades, o calendário e os cálculos pelos dois métodos. A implementação é avaliada pelos critérios abaixo.

| Critério futuro | Evidência de aceite |
|---|---|
| CA01 · RF01–02 | Repetir a carga e obter as contagens previstas, sem alterar o CSV ou duplicar itens. Validar ausência, preço inválido, cópia, conflito e rollback em testes separados. |
| CA02 · RF03–04 | Reproduzir em SQL todos os valores das tabelas de controle, mantendo 11 itens após as junções e os quatro meses em ordem. |
| CA03 · RF05–06 | Reproduzir os mesmos resultados no Metabase, inclusive pedido misto, filtro vazio e item gratuito. Exibir fevereiro isolado com +35,71%, dia 10 de fevereiro com variação N/D, março com −100,00% e abril com N/D. |
| CA04 · RF07 e RNF01–03 | Demonstrar configuração local reproduzível, permissões de leitura, persistência, testes em CI e conferência do painel com os controles, sem credenciais expostas. |
