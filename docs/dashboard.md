# Vendas · Desempenho comercial

O painel local da edição Community v0.66.3 combina os [indicadores](indicators.md)
com o [detalhe por item](../sql/i08_details.sql). As barras azuis representam
reais e a linha laranja usa o eixo percentual à direita. A tabela adjacente
reutiliza I05 para mostrar valores exatos e sinal, inclusive quando um único
mês reduz a linha a um ponto. As barras verdes comparam categorias.

![Ano de 2025 com dados fictícios](annual.png)

## Instalação limpa no Linux Mint 22.2

1. Siga o [README](../README.md) para preparar Docker Compose e o arquivo
   privado de ambiente. Use um projeto novo para a base anual, com a porta
   3000 livre. Na raiz, execute uma vez em Bash.

```bash
export LOCAL_UID="$(id -u)" LOCAL_GID="$(id -g)"
export SALES_INPUT="$PWD/data_local/sales_2025.csv" SALES_OUTPUT="$PWD/output"
mkdir -p data_local output
docker compose build python loader model
docker compose run --rm --no-deps python
docker compose up -d --build --wait --wait-timeout 420
docker compose run --rm loader
docker compose run --rm model annual
```

2. Em http://127.0.0.1:3000 configure o idioma português brasileiro nas
   preferências e cadastre Vendas seguindo o [guia do modelo](model.md).
   Mantenha o compartilhamento público desativado. Em Administração → Bancos
   de dados → Vendas, leia o ID numérico da fonte na URL de edição.
3. Execute o comando abaixo em terminal interativo com Python 3.12.
   O [provisionador](../dashboard.py) usa somente a biblioteca padrão.
   Digite o login e a senha do administrador local nas solicitações ocultas.
   A sessão criada é encerrada ao final.

```bash
read -rp "ID da fonte Vendas: " fonte
python3 dashboard.py "$fonte"
```

Abra o endereço local impresso. O script cria a coleção exclusiva
**Comercial · Indicadores de vendas · Portfólio**. Repita apenas o passo 3 para reaplicar
o layout e as consultas. O script identifica objetos pela coleção, fonte e
marcadores nas descrições. Recusa colisões e cartões externos. Preserve as
descrições e não mova, duplique ou renomeie a coleção. Faça personalizações
em cópias fora dela. Execute um provisionamento por vez. A API não oferece
transação conjunta e uma interrupção pode exigir repetir o comando.
As perguntas avulsas criadas manualmente fora da coleção são independentes.

## Uso e conferência

Os nove cartões recebem Início e Fim inclusivos e listas de códigos textuais
de produto e categoria. Informe códigos completos, preservando zeros. Use
início menor ou igual ao fim. Limpe as quatro seleções para restaurar o ano,
pois o Metabase pode recordar o último recorte. Os agrupamentos vazios usam
o aviso nativo de ausência de resultados. Sem itens, os três primeiros KPIs
valem zero e o ticket mostra N/D. A falta de uma base mensal positiva e
completa ou um mês parcial gera N/D na comparação. Alguns eixos abreviam
milhares e tabelas podem exigir rolagem.

| Período | Faturamento | Pedidos | Unidades | Ticket |
|---|---:|---:|---:|---:|
| 2025 | R$ 31.510,15 | 240 | 1.832 | R$ 131,29 |
| Fevereiro de 2025 | R$ 3.350,75 | 20 | 161 | R$ 167,54 |

O ano contém 602 itens, 12 meses, oito produtos e três categorias.
De 01/02 a 28/02, a comparação com R$ 2.894,45 de janeiro dá +15,76%.
Produto 001 e categoria 02 juntos não retornam itens.

![Fevereiro de 2025 com dados fictícios](feb.png)

Para validar em projetos separados com a porta 3000 livre, execute
`bash tests/loading.sh` e `bash tests/smoke.sh`. O segundo script cria e
reaplica o painel pela API e [confere as consultas](../tests/verify_dashboard.py)
com filtros. As capturas foram conferidas no Chromium em instância temporária
com metadados H2 e PostgreSQL analítico do Compose. A instalação normal e
a CI usam PostgreSQL também para metadados. A CI não valida pixels.
