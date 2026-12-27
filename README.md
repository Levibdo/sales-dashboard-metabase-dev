# Dashboard comercial com Metabase

**602 itens, 240 pedidos e R$ 31.510,15 em vendas fictícias.** Se cada linha do CSV fosse contada como uma compra, o ticket médio cairia de R$ 131,29 para R$ 52,34. O painel permite conferir o cálculo até o item de origem e investigar como produtos e categorias contribuem para a receita.

[Instalação](#primeira-execução-no-linux-mint-222) · [Painel](docs/dashboard.md) · [Contrato](docs/requirements.md) · [Testes](#testes-e-github-actions) · [Portfólio](docs/portfolio.md)

![Painel anual no Metabase com KPIs, evolução, ranking, categorias e detalhe das vendas](docs/annual.png)

## Como interpretar os números

O projeto apoia a análise comercial de pedidos concluídos em BRL. O gerador usa uma semente fixa para produzir 20 pedidos por mês. Assim, a diferença de receita entre dois meses completos da base anual vem do valor por pedido. Os dados são sintéticos e não sustentam previsões de demanda real.

| Recorte | Pedidos | Unidades | Faturamento | Ticket médio |
|---|---:|---:|---:|---:|
| 2025 | 240 | 1.832 | R$ 31.510,15 | R$ 131,29 |
| Fevereiro de 2025 | 20 | 161 | R$ 3.350,75 | R$ 167,54 |
| Amostra de controle separada | 6 | 20 | R$ 269,50 | R$ 44,92 |

Selecione **01/02/2025 a 28/02/2025**. A variação de **+15,76%** usa janeiro (R$ 2.894,45), mesmo fora da janela visível. Selecione apenas parte de fevereiro para ver a receita parcial com variação N/D.

<details>
<summary>Ver a captura real de fevereiro no Chromium</summary>

![Fevereiro com filtros de data, faturamento e variação mensal](docs/feb.png)

</details>

## Arquitetura e fluxo de dados

```mermaid
flowchart LR
    G[Gerador Python e Pandas] --> CSV[CSV fictício]
    CSV --> V[Extração e validação]
    V --> L[Carga transacional]
    L --> R[Resumo e rejeições locais]
    subgraph A[PostgreSQL analítico]
        S[public.sales_items] --> M[Dimensões e fato por item]
        M --> Q[Views analytics]
    end
    L --> S
    Q -->|Leitura| MB[Metabase Community]
    P[dashboard.py e SQL versionado] -->|API local| MB
    MB <--> D[PostgreSQL de metadados]
    MB --> B[Navegador local]
```

O [modelo dimensional](docs/model.md) separa o preço histórico e a quantidade na fato `fact_item`. Cada item aponta para um dia e um produto. O produto aponta para uma categoria. As junções muitos para um mantêm uma linha por chave. O calendário cobre inclusive dias sem vendas. A [atualização do modelo](src/model.py) é explícita após cada carga.

### Dicionário do CSV

| Campo | Tipo no PostgreSQL | Regra |
|---|---|---|
| `order_id` | TEXT | Pedido com uma única data |
| `item_id` | TEXT | Único dentro do pedido |
| `order_date` | DATE | Data civil ISO AAAA-MM-DD |
| `product_id` | TEXT | Produto com nome e categoria estáveis |
| `product_name` | TEXT | Rótulo do produto |
| `category_id` | TEXT | Código da categoria |
| `category_name` | TEXT | Rótulo estável da categoria |
| `quantity` | INTEGER | Unidades positivas |
| `unit_price` | NUMERIC(12,2) | BRL por unidade, inclusive zero |

Todos os campos são obrigatórios. A chave é `(order_id, item_id)`. O valor do item é `quantity × unit_price`. Os códigos preservam zeros à esquerda.

### Indicadores e SQL

Os filtros de data inclusiva, produto e categoria selecionam itens antes das agregações. Em uma compra mista, somente os itens selecionados contribuem para o valor e o pedido conta uma vez. Cada lista aceita vários códigos. Filtros diferentes se intersectam.

| Consulta nativa | Cálculo |
|---|---|
| [I01 · Faturamento](sql/i01_revenue.sql) | Soma dos valores dos itens |
| [I02 · Pedidos](sql/i02_orders.sql) | Contagem distinta de pedidos |
| [I03 · Unidades](sql/i03_units.sql) | Soma das quantidades |
| [I04 · Ticket](sql/i04_ticket.sql) | Faturamento por pedido distinto, N/D sem pedidos |
| [I05 · Evolução](sql/i05_monthly.sql) | Variação percentual sobre o mês civil anterior completo e positivo |
| [I06 · Produtos](sql/i06_products.sql) | Ranking por faturamento, inclusive itens gratuitos |
| [I07 · Categorias](sql/i07_categories.sql) | Receita por código, com desempate pelo código |
| [Detalhe](sql/i08_details.sql) | Itens filtrados com preço e total |

Os modelos SQL acima usam [variáveis do Metabase](docs/indicators.md). Para conferir pelo terminal use as consultas de controle abaixo. O painel tem nove cartões porque I05 alimenta o gráfico e a tabela de comparação.

## Tecnologias, serviços e isolamento

| Serviço | Versão | Finalidade |
|---|---|---|
| `analytics` | PostgreSQL 16.16 Alpine | Banco `sales`, rede interna `analytics`, volume `sales_data` |
| `metadata` | PostgreSQL 16.16 Alpine | Banco `metabase`, rede interna `metadata`, volume `metadata_data` |
| `metabase` | Metabase Community v0.66.3 | Aplicação local em http://127.0.0.1:3000 pela rede `web` |
| `python` | Python 3.12.14 slim, Pandas 3.1.2 | Processo manual sem rede para gerar o arquivo |
| `loader` | Python 3.12.14, Pandas 3.1.2 e Psycopg 3.2.13 | Carga manual pela rede interna `analytics` |
| `model` | Python 3.12.14 e Psycopg 3.2.13 | Atualiza o esquema analytics na rede analítica |

Cada banco tem um administrador próprio. O [script de inicialização](metadata.sql) cria uma conta separada, sem privilégios de superusuário, criação de bancos ou de papéis, para o Metabase executar suas migrações. O privilégio CREATE no banco de metadados permite instalar extensões confiáveis como citext. O aplicativo participa das redes internas de metadados e de análise, sem receber senhas administrativas. Nenhuma porta PostgreSQL é publicada. O gerador não recebe credenciais. O serviço de carga recebe apenas a senha do PostgreSQL analítico e usa a conta inicial sales_admin para criar a tabela local. Essa conta possui privilégios administrativos dentro do banco dedicado. Metabase, gerador e carga executam sem privilégios administrativos no Linux.

## Primeira execução no Linux Mint 22.2

Use Bash, Git, Python 3.12 como `python3`, curl, Docker Engine 28 ou superior com BuildKit e Compose v2 recente com `up --wait`. Execute como usuário comum com acesso ao Docker. O primeiro build precisa de internet e certificados TLS confiáveis. Reserve a porta local 3000. A JVM usa até 1 GiB de heap e requer memória adicional para inicialização.

Para baixar o projeto e entrar na pasta local, execute

```bash
git clone https://github.com/Levibdo/sales-dashboard-metabase-dev.git
cd sales-dashboard-metabase-dev
```

O Compose usa o nome interno `sales-dashboard-portfolio` para localizar os volumes existentes. Mantenha esse nome ao reutilizar uma instalação. Na primeira instalação, confira se o nome e os volumes estão livres.

```bash
python3 --version
docker version
docker compose version
docker compose ls -a
docker volume ls
```

### Configuração privada

Apenas no primeiro uso, crie o `.env` a partir de [.env.example](.env.example). O comando recusa sobrescrever arquivos e gera valores independentes sem imprimi-los. Não use variáveis homônimas exportadas no shell, pois elas têm precedência sobre o arquivo.

```bash
(
  umask 077
  python3 - <<'PY'
from pathlib import Path
from secrets import token_hex

with Path(".env").open("x", encoding="utf-8") as output:
    for line in Path(".env.example").read_text().splitlines():
        if line.endswith("="):
            output.write(line + token_hex(32) + "\n")
PY
)
docker compose --profile manual config -q
```

Mantenha o arquivo privado e preserve seus valores. As chaves MB_ENCRYPTION_SECRET_KEY e MB_SESSION_SECRET_KEY protegem, respectivamente, as credenciais salvas pelo Metabase e a assinatura das sessões. Não as regenere ao reiniciar. As senhas são aplicadas na inicialização de volumes vazios. Editar o arquivo depois não altera as contas existentes. Não divulgue o resultado de `docker compose config` sem `-q`, inspeções completas dos contêineres ou logs com configurações locais.

### Iniciar e verificar

```bash
docker compose up -d --build --wait --wait-timeout 420
docker compose ps
curl --noproxy '*' -fsS http://127.0.0.1:3000/api/health
```

Aguarde os três serviços saudáveis. Os bancos usam `pg_isready` por TCP e a aplicação consulta `/api/health`. A resposta deve indicar `status` igual a `ok`. Abra http://127.0.0.1:3000 apenas no computador local. A tela inicial pode solicitar configuração. Conclua a configuração local de administrador e escolha português brasileiro. Mantenha o compartilhamento público desativado.

### Gerar o CSV de demonstração

```bash
mkdir -p data_local
export LOCAL_UID="$(id -u)" LOCAL_GID="$(id -g)"
docker compose build python
docker compose run --rm --no-deps python
wc -l data_local/sales_2025.csv
sha256sum data_local/sales_2025.csv
```

O [gerador](generate.py) usa a semente fixa 2025, o calendário de janeiro a dezembro de 2025 e 20 pedidos por mês. São 602 itens em 240 pedidos com um a quatro itens, oito produtos e três categorias. Preços em centavos inteiros passam por Decimal e são escritos com duas casas. O arquivo tem 603 linhas contando o cabeçalho. O CSV UTF-8 usa LF e segue as nove colunas do contrato. A chave composta é `order_id` e `item_id`. O preço zero é intencional.

O gerador escreve somente `sales_2025.csv` no diretório montado. Se o arquivo existir, a operação falha para preservar os dados. Para repetir a geração, use outra pasta vazia e compare os hashes.

```bash
second="$(mktemp -d "$PWD/data_local/repeticao-XXXXXX")"
docker compose run --rm --no-deps -v "$second:/data" python
cmp data_local/sales_2025.csv "$second/sales_2025.csv"
```

A [amostra reduzida](examples/sales.csv) permanece separada, com 11 itens de seis pedidos e quatro meses de cobertura. Ela serve para conferir os indicadores. Os totais dessa amostra não se aplicam à base anual.

## Carga e conferência no PostgreSQL analítico

Para conferir as duas bases separadamente sem tocar na instalação habitual, rode
`bash tests/loading.sh` na raiz. O script ignora o arquivo de ambiente habitual,
gera uma senha temporária, usa um projeto Compose exclusivo e inicia apenas
`analytics`. Os testes do PostgreSQL usam bancos separados. O script também
executa o serviço `loader` duas vezes com a amostra e grava relatórios em
`output/<projeto>/<run_id>/`. Ao terminar, remove os contêineres e redes de teste e preserva o volume.

### Carga manual

Com o `.env` preparado, escolha **uma** fonte por instalação para reproduzir
os totais abaixo. Os comandos seguintes gravam no banco do projeto. O
[gerador](generate.py) precisa ter sido executado antes de usar a base anual.

```bash
export LOCAL_UID="$(id -u)" LOCAL_GID="$(id -g)"
export SALES_INPUT="$PWD/data_local/sales_2025.csv"
# Alternativa em outro projeto vazio para a amostra
# export SALES_INPUT="$PWD/examples/sales.csv"
export SALES_OUTPUT="$PWD/output"
mkdir -p "$SALES_OUTPUT"
docker compose build loader
docker compose up -d --wait analytics
docker compose run --rm loader
docker compose run --rm loader
```

O CSV é montado somente para leitura. A segunda chamada verifica a
idempotência. Cada tentativa confirmada gera uma pasta com identificador
próprio. Para repetir a demonstração em banco vazio, use outro nome de
projeto Compose e uma pasta de saída própria. Não remova os volumes
anteriores. Carregar os dois arquivos no mesmo banco acumula os itens.

| Fonte em destino vazio | Itens | Pedidos | Produtos | Categorias | Meses com vendas | Inseridos na repetição |
|---|---:|---:|---:|---:|---:|---:|
| Amostra | 11 | 6 | 4 | 2 | 3 | 0 |
| Anual | 602 | 240 | 8 | 3 | 12 | 0 |

### Regras e relatórios

- A [extração](src/source.py) lê CSV UTF-8 com BOM opcional, vírgula e
  cabeçalho exato. Preserva os bytes e os códigos textuais, inclusive NA e
  zeros à esquerda. O registro lógico começa em 1 após o cabeçalho.
- Todos os campos são obrigatórios. IDs são textos não vazios, sensíveis à
  caixa. A normalização remove só espaços ASCII e tabulações nas pontas.
  Data ISO real, quantidade inteira positiva até 2147483647 e preço entre
  0 e 9999999999.99 seguem o contrato. Validar a escala antes da conversão
  para Decimal evita arredondamento silencioso no NUMERIC(12,2).
- Para uma mesma chave de pedido e item, conteúdos tipados divergentes
  rejeitam o grupo inteiro. Depois, verificar simultaneamente a data por
  pedido, o nome e a categoria por produto e o nome por categoria.
  Cópias idênticas restantes mantêm a primeira origem.
- A [carga](src/load.py) cria a [tabela de entrada](sql/items.sql) se
  necessário, compara chaves e entidades e insere só novidades por parâmetros.
  A transação bloqueia escritas concorrentes na tabela durante a comparação.
  Uma divergência com o destino preserva os dados gravados. Erro SQL antes
  do commit reverte o lote inteiro.
- `summary.json` inclui `run_id`, `read`, `accepted`, `rejected`,
  `duplicates`, `inserted` e `unchanged`. Vale
  `read = accepted + rejected + duplicates` e
  `accepted = inserted + unchanged`.
- `rejected.csv` contém `record_number,field,reason`, uma linha por motivo,
  sem valores brutos. Uma origem com vários motivos conta uma única vez em
  `rejected`. As causas são `missing_field`, `invalid_order_date`,
  `invalid_quantity`, `invalid_unit_price`, `key_conflict` (chave composta),
  `batch_conflict` (entidade divergente no lote) ou `target_conflict`
  (divergência no destino). Sem rejeições, permanece só o cabeçalho.

A carga suporta um escritor e processamento em memória. A CLI retorna 0
para conclusão, inclusive com rejeições, 2 para entrada estrutural inválida,
3 para falha do banco ou confirmação incerta e 1 para falha interna ou de
relatório. Em confirmação incerta, confira as chaves antes de afirmar
contagens. Os arquivos só são publicados após commit. Uma falha de disco
posterior não desfaz a carga. Corrija a saída e reexecute para obter um novo
resumo com as contagens da nova tentativa.

### Consultas de controle

```bash
for query in sql/monthly.sql sql/categories.sql; do
  docker compose exec -T analytics psql -X -v ON_ERROR_STOP=1 -U sales_admin -d sales < "$query"
done
```

A [consulta mensal](sql/monthly.sql) inclui os meses vazios entre o primeiro
e o último mês carregados. Na amostra, os totais de janeiro a abril são
R$ 70,00, R$ 95,00, R$ 0,00 e R$ 104,50. A [consulta por categoria](sql/categories.sql)
retorna R$ 179,50 em Papelaria e R$ 90,00 em Casa. São **11 itens, 6 pedidos,
20 unidades e R$ 269,50**. Somar os pedidos das categorias contaria duas
vezes os pedidos mistos. Para um conjunto sem itens, as consultas não
retornam linhas. Essas consultas de entrada independem do calendário persistente do modelo.

## Modelo dimensional e conexão de leitura

Após a carga, siga o [guia do modelo, diagrama e conexão](docs/model.md).
Se o seu `.env` ainda não contiver `READER_PASSWORD`, acrescente a chave
com uma senha nova e exclusiva antes da primeira migração. Preserve os demais
valores. O serviço manual `model` aplica as migrações em uma transação.

```bash
docker compose build model
docker compose run --rm model annual
```

Use `sample` no lugar de `annual` para a amostra, em seu próprio
projeto. Repita a atualização após novas cargas. Cadastre no Metabase a
fonte PostgreSQL `analytics:5432`, banco `sales`, esquema `analytics`, com
o usuário `metabase_reader` e a senha exclusiva. A conexão de metadados
em `metadata` permanece separada.

### Criar o painel pela API local

Em Administração → Bancos de dados → Vendas, obtenha o ID numérico da fonte na URL de edição. Na raiz, execute com Python 3.12 e biblioteca padrão.

```bash
read -rp "ID da fonte Vendas: " fonte
python3 dashboard.py "$fonte"
```

Informe o login e a senha do Metabase nos campos ocultos do terminal e abra o endereço local impresso. O [provisionador](dashboard.py) confere o leitor e reaplica o layout e as perguntas da coleção gerenciada. Preserve os marcadores de descrição, mantenha personalizações em outra coleção e execute uma vez por vez. A [reprodução do dashboard](docs/dashboard.md) detalha os filtros e a recuperação após interrupção.

### Parar sem apagar volumes

```bash
docker compose stop
```

Para retomar, repita o comando de inicialização com o mesmo projeto e arquivo de ambiente. Os volumes preservam os dados dos bancos. O CSV fica no host em `data_local/`.

## Testes e GitHub Actions

Pare a instalação local antes do teste de infraestrutura para liberar a porta 3000. O teste exige acesso ao Docker e não usa o PostgreSQL do host.

```bash
docker build --target test -t dashboard:check .
docker run --rm --network none dashboard:check
bash tests/signals.sh
bash tests/lifecycle.sh loading
bash tests/lifecycle.sh smoke
```

Se o build exigir uma autoridade certificadora local, forneça o pacote de certificados confiável ao BuildKit sem desativar a verificação TLS. Para o gerador e a carga, use o nome de imagem correspondente ao projeto padrão.

```bash
docker build --secret id=ca_bundle,src=/etc/ssl/certs/ca-certificates.crt --target test -t dashboard:check .
docker build --secret id=ca_bundle,src=/etc/ssl/certs/ca-certificates.crt --target generator -t sales-dashboard-portfolio-python .
docker build --secret id=ca_bundle,src=/etc/ssl/certs/ca-certificates.crt --target loader -t sales-dashboard-portfolio-loader .
CA_BUNDLE=/etc/ssl/certs/ca-certificates.crt bash tests/loading.sh
```

O [workflow do GitHub Actions](.github/workflows/tests.yml) executa a suíte sem rede e repete a descoberta de testes com o banco isolado. Os casos que dependem do PostgreSQL são pulados na primeira passagem. Os comandos acima permitem reproduzir localmente os 22 testes e as verificações de integração.

- O [controle SQL independente](tests/control.sql) parte da tabela de entrada e confere sete indicadores em seis recortes da amostra pela API.
- O [teste do painel](tests/verify_dashboard.py) confere filtros, totais e IDs estáveis na reexecução. O [teste de infraestrutura](tests/smoke.sh) verifica portas, logs e persistência após recriar os serviços.
- O [teste de limpeza](tests/lifecycle.sh) verifica os códigos 47 (falha deliberada) e 0 (sucesso). Cada projeto libera as próprias redes e contêineres. Volumes, imagens e relatórios permanecem. Os avisos de falha de limpeza em `signals.sh` fazem parte da simulação.

## Limitações e evoluções possíveis

O escopo cobre vendas brutas em uma moeda. Descontos, devoluções e custos exigiriam novas regras antes de analisar margem. A carga em memória pressupõe um escritor. A API do Metabase não oferece uma transação única para o painel. Interrupções abruptas podem deixar recursos. Consulte as [limitações e instruções de inspeção](docs/limitations.md).

Para volumes maiores, seria possível avaliar carga em lotes com uma tabela intermediária para detectar conflitos entre lotes. Outra evolução seria automatizar a conferência visual em diferentes resoluções. Ambas ficam fora do MVP.

Projeto de portfólio com [desenvolvimento assistido e roteiro técnico](docs/portfolio.md). [Licença MIT](LICENSE).
