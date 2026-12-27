# Modelo dimensional de vendas

O esquema PostgreSQL `analytics` recebe os itens aceitos da tabela de entrada
`public.sales_items`. A atualização é explícita após a carga. O catálogo é
estável pelo [contrato](requirements.md). O preço permanece no item porque
pode mudar de uma venda para outra.

## Chaves e cardinalidades

```mermaid
erDiagram
    dim_category ||--o{ dim_product : classifica
    dim_product ||--o{ fact_item : identifica
    dim_calendar ||--o{ fact_item : data
    dim_category {
        text category_id PK
        text category_name
    }
    dim_product {
        text product_id PK
        text product_name
        text category_id FK
    }
    dim_calendar {
        date day PK
        date month_start
    }
    fact_item {
        text order_id PK
        text item_id PK
        date order_date FK
        text product_id FK
        integer quantity
        numeric unit_price
    }
```

- **Grão da fato** — um item por par `(order_id, item_id)`. O pedido pode
  reunir vários produtos. Contar linhas como pedidos superestima compras.
- **Produto e categoria** — cada item exige um produto. Cada produto exige
  uma categoria. As chaves textuais preservam zeros iniciais. A categoria é
  alcançada pelo produto, sem caminho redundante na fato.
- **Calendário** — cada item exige um dia. Cada dia admite zero ou muitos
  itens. O mês de referência é o primeiro dia do mês civil, derivado da data.
- **Índices** — as chaves primárias asseguram unicidade. Índices adicionais
  cobrem as FKs de data, produto e categoria e a coluna de mês do calendário.

## Aplicação e reexecução

Execute os passos de configuração e carga do [README](../README.md) em uma
instalação própria para cada conjunto. A configuração inicial já gera a senha
de leitura. Se a chave `READER_PASSWORD` estiver ausente no `.env`, adicione-a
com uma senha forte e exclusiva gerada em um gerenciador de senhas.
Não imprima o arquivo nem passe a senha pela linha de comando.

```bash
docker compose --profile manual config -q
docker compose build model
docker compose run --rm model sample
docker compose run --rm model sample
```

Para o arquivo anual, substitua as duas ocorrências de `sample` por
`annual` depois de carregar apenas a base anual em outro projeto.
A cobertura é uma declaração do operador. Ela não depende do nome do
arquivo nem das datas mínima e máxima observadas.

| Perfil | Intervalo inclusivo | Dias | Meses | Produtos | Categorias | Itens | Pedidos | Unidades | Faturamento |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| sample | 2025-01-01 a 2025-04-30 | 120 | 4 | 4 | 2 | 11 | 6 | 20 | R$ 269,50 |
| annual | 2025-01-01 a 2025-12-31 | 365 | 12 | 8 | 3 | 602 | 240 | 1.832 | R$ 31.510,15 |

O [executor](../src/model.py) usa a conta administrativa apenas no serviço
de migração, dentro da rede analítica. Na mesma transação ele bloqueia
escritas na origem, aplica os passos abaixo e confirma ao final.

1. [Estrutura](../sql/010_dimensions.sql) cria as tabelas e os índices
   ausentes e reaplica as views. O executor insere diariamente as datas
   da cobertura, inclusive as que não têm vendas.
2. [Sincronização](../sql/020_refresh.sql) acrescenta chaves novas na ordem
   categoria, produto e fato. Compara o conteúdo integral da origem com
   `analytics.v_items` por chave e confere a quantidade de linhas.
3. [Permissões](../sql/030_reader.sql) concede leitura sobre objetos
   explícitos. A primeira execução cria o login com verificador SCRAM.
   Reexecutar não redefine a senha. Alterar o arquivo de ambiente não gira
   a senha de uma conta existente.

A view `v_items` expõe as nove colunas da origem, o mês e o valor exato
do item. Cada FK aponta para uma PK, portanto as junções são muitos para
um. A view `v_months` tem uma linha por mês coberto. Parta dela com
`LEFT JOIN` ao conferir meses vazios. Juntar itens a todos os dias pelo
mês multiplicaria o valor de cada venda.

O MVP presume dados de origem incrementais e um escritor por vez. Uma
cobertura que exclua dias já registrados ou vendas existentes é recusada.
A ampliação é possível. Divergências nos itens não são sobrescritas e
interrompem a transação. Não há remoção de histórico nem atualização
automática após a carga. O modelo exige a tabela de itens carregados, inclusive
para um lote só com cabeçalho.

## Metabase local

1. Use `docker compose up -d --build --wait --wait-timeout 420` para aplicar
   a configuração de redes. Acesse http://127.0.0.1:3000 com a administração
   local do Metabase e conclua a configuração inicial se necessário.
2. Na administração, em Bancos de dados, adicione uma fonte PostgreSQL
   chamada **Vendas**. Use host `analytics`, porta `5432`, banco `sales`,
   usuário `metabase_reader` e a senha privada de leitura. Restrinja a
   sincronização ao esquema `analytics`. A conexão local usa a rede interna
   do Compose e o PostgreSQL padrão do projeto, sem porta publicada.
3. Salve, sincronize o esquema e confira a origem pelo editor SQL. A conta
   `metabase_app` continua restrita ao serviço separado de metadados. Nunca
   use a senha do administrador analítico como credencial de consulta.

```sql
SELECT current_user, current_database(), count(*) AS itens,
       count(DISTINCT (order_id, item_id)) AS chaves,
       count(DISTINCT order_id) AS pedidos, sum(quantity) AS unidades,
       sum(item_total) AS faturamento
FROM analytics.v_items;

SELECT m.month_start, count(v.item_id) AS itens
FROM analytics.v_months m
LEFT JOIN analytics.v_items v USING (month_start)
GROUP BY m.month_start ORDER BY m.month_start;
```

O usuário deve ser `metabase_reader`, o banco `sales` e as colunas itens e
chaves devem coincidir. Na amostra, os quatro meses têm 4, 3, 0 e 4 itens.
A conta não recebe acesso à tabela de entrada. O modo de leitura padrão é
uma proteção adicional às permissões SQL. Os catálogos de sistema que o
PostgreSQL disponibiliza para descoberta de metadados permanecem visíveis.

## Conferência isolada

```bash
bash tests/loading.sh
bash tests/smoke.sh
```

O [teste do modelo](../tests/test_model.py) usa conexões reais de
administrador e leitor. Desativa o padrão de somente leitura na sessão de
teste para provar que as permissões barram escrita. Compara todas as linhas
com a fonte, inclusive após reexecução. O [teste de infraestrutura](../tests/smoke.sh)
cria uma instalação isolada, configura uma conta fictícia de teste e
verifica pela [API](../tests/verify_metabase.py) usuário, banco e itens.
Deixe a porta 3000 livre. Não execute o auxiliar de configuração na sua
instalação habitual. Os scripts preservam os volumes.
