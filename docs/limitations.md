# Limitações e verificação integrada

## Linux Mint 22.2

Use os pré-requisitos do [README](../README.md), na raiz do projeto.
Reserve a porta 3000 para o teste de infraestrutura. Se estiver ocupada,
adie o teste. Confira antes o espaço com `docker system df` e `df -h .`.

```bash
bash tests/signals.sh
bash tests/lifecycle.sh loading
bash tests/lifecycle.sh smoke
```

O primeiro comando usa uma função que simula Docker e uma falha na
limpeza. Envia sinais reais a shells de teste. Os avisos de limpeza
incompleta são esperados nessa simulação. Os outros dois comandos usam
Docker real. Cada um provoca uma saída 47 após iniciar o PostgreSQL
analítico de teste e depois executa o fluxo normal em outro projeto.
O verificador exige os códigos 47 e 0, ausência de redes e contêineres
e presença dos volumes criados. A falha deliberada ocorre antes do
Metabase. Os scripts individuais continuam disponíveis para uma execução
normal com a mesma limpeza automática.

## Redes e recursos preservados

O antigo `stop` deixava redes e contêineres parados a cada nome novo.
O Docker pode esgotar os intervalos de sub-rede e recusar outra rede
com `all predefined address pools have been fully subnetted`.

Agora cada execução anuncia um nome com sufixo aleatório, ignora o
arquivo privado de ambiente e usa `-p` e arquivo Compose explícitos.
O [tratamento de saída](../tests/project.sh) inclui o perfil manual,
remove avulsos residuais pelos rótulos exclusivos e executa
`down --remove-orphans` somente naquele projeto. Os volumes nomeados,
imagens, cache de build e relatórios locais permanecem e consomem disco.
Nenhuma execução recupera automaticamente redes de projetos antigos.
Se os intervalos já estiverem esgotados, o mantenedor precisará identificar
os projetos antigos e revisar sua propriedade antes de qualquer intervenção.

Para inspecionar sem alterar nada, copie o nome completo anunciado na execução.

```bash
read -rp "Projeto de teste: " projeto
filtro="label=com.docker.compose.project=$projeto"
docker ps -a --filter "$filtro" --format '{{.Names}} {{.Status}}'
docker network ls --filter "$filtro"
docker volume ls --filter "$filtro"
```

HUP, INT e TERM levam aos códigos 129, 130 e 143. Bash pode aguardar um
processo em primeiro plano antes de tratar o sinal. O código original é
preservado mesmo se a limpeza falhar. Nesse caso confira os avisos e as
listagens. SIGKILL, desligamento abrupto e daemon indisponível podem
deixar recursos. Não reutilize nomes de teste em outros serviços.

## Cobertura e limites

- O [controle SQL](../tests/control.sql) consulta a origem carregada de
  11 itens, calcula o ticket pela média por pedido e gera os quatro meses
  da amostra. Compara I01–I07 pela API nos seis recortes. Esse controle
  específico não detecta sozinho erros de extração. O CSV e os resultados
  fixos do contrato são conferidos separadamente.
- O painel anual usa dados fictícios gerados em memória temporária no
  contêiner. A CI verifica consultas e filtros pela API. Após recriação
  verifica os marcadores dos bancos, os itens e o registro do painel.
  Renderização e estado visual de filtros dependem do navegador.
- A carga trabalha em memória e pressupõe um escritor. A criação do
  painel envolve várias chamadas sem transação conjunta.
- A inspeção dos logs dos serviços procura os valores literais dos seis
  segredos temporários antes e depois da recriação. Não cobre versões
  transformadas, todas as mensagens do cliente ou logs externos.
  Não compartilhe configurações expandidas, logs brutos ou credenciais.
