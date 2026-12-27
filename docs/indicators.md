# Indicadores comerciais no Metabase

Use o [modelo dimensional](model.md) atualizado com um único conjunto
fictício por instalação. Confirme o banco Vendas e a conta de leitura
pela consulta de controle do modelo antes de criar as perguntas.

## Criar as perguntas

1. Em http://127.0.0.1:3000 escolha **Novo → Consulta SQL**, selecione
   **Vendas** e cole o conteúdo integral de um dos arquivos abaixo.
   Os blocos opcionais e variáveis são sintaxe do Metabase. O SQL bruto
   depende desse processamento antes de chegar ao PostgreSQL.
2. Na barra de variáveis configure `start_date` e `end_date` como **Data**
   simples, com rótulos Início e Fim. Configure `products` e `categories`
   como **Texto**, com entrada de múltiplos valores, rótulos Produto e
   Categoria. Use os códigos textuais, por exemplo `001` e `002` em
   entradas separadas. Preserve zeros iniciais. Deixe tudo opcional e
   sem padrão. Não associe a filtros de campo.
3. Execute sem filtros, escolha a visualização indicada, salve numa
   coleção local com o nome da tabela abaixo e repita para cada arquivo.
   Configure reais com duas casas e contagens sem casas. Na série use
   mês/ano e duas casas com sufixo %, sem multiplicar por 100 novamente.
   Leia nulos como **N/D**, tabelas vazias como **Sem dados**.

| Nome | SQL nativo | Visualização |
|---|---|---|
| Faturamento total | [I01](../sql/i01_revenue.sql) | Número em R$ |
| Pedidos distintos | [I02](../sql/i02_orders.sql) | Número |
| Unidades vendidas | [I03](../sql/i03_units.sql) | Número |
| Ticket médio por pedido | [I04](../sql/i04_ticket.sql) | Número em R$ |
| Evolução e variação mensal | [I05](../sql/i05_monthly.sql) | Tabela de mês, R$ e variação |
| Ranking de produtos | [I06](../sql/i06_products.sql) | Tabela por posição crescente |
| Faturamento por categoria | [I07](../sql/i07_categories.sql) | Barras por código, ordenadas pelo valor |

## Conferência

O intervalo é inclusivo. Informe início menor ou igual ao fim. O tipo
`daterange` rejeita limites invertidos. Sem um limite, a seleção se estende
até o extremo disponível. Cada lista forma uma união e os filtros se
intersectam antes das somas. Limpar tudo restaura o conjunto completo.

O ticket divide o valor dos itens selecionados pelos pedidos distintos
que ainda têm itens. Na amostra, Papelaria (`01`) tem quatro pedidos e
R$ 179,50, ticket R$ 44,88. Casa (`02`) também tem quatro, mas há dois
pedidos compartilhados. O total é seis. O produto `004` conta um pedido
e uma unidade com ticket zero. Produto `001` com categoria `02` dá zero
pedidos, ticket N/D e nenhum grupo. Os nomes apenas rotulam códigos.
Empates seguem o código crescente. Dinheiro permanece em NUMERIC.

| Base | Itens | Pedidos | Unidades | Faturamento | Ticket |
|---|---:|---:|---:|---:|---:|
| Amostra | 11 | 6 | 20 | R$ 269,50 | R$ 44,92 |
| Anual | 602 | 240 | 1.832 | R$ 31.510,15 | R$ 131,29 |

I05 usa o calendário coberto. Na amostra, janeiro tem R$ 70,00 sem base.
Fevereiro isolado compara R$ 95,00 com janeiro (+35,71%). Apenas
10/02/2025 dá R$ 80,00 e N/D. Março permanece com zero (−100,00%).
Abril tem R$ 104,50 e N/D pela base zero. A comparação busca o mês civil
anterior completo com os mesmos filtros de itens, mesmo fora da seleção.
Confira os demais [controles independentes](requirements.md).

## Testes em Linux Mint 22.2

Com os pré-requisitos do [README](../README.md), Docker Compose e porta
3000 livre, execute na raiz do projeto em terminal Bash.

```bash
bash tests/loading.sh
bash tests/smoke.sh
```

O primeiro script verifica a carga e o modelo. O segundo cria um ambiente
isolado com bancos separados para as duas bases e executa os sete arquivos
via [API nativa](../tests/verify_metabase.py) em `/api/dataset`. Compara os
valores e recortes da amostra e reconcilia cada agrupamento anual com o
faturamento. Não execute o auxiliar Python diretamente na instalação pessoal.
Os scripts preservam os volumes. A API verifica os resultados das consultas.
A apresentação visual das perguntas salvas requer conferência no navegador.
