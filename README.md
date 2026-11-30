# T3 — SIASUS: produção ambulatorial de Ijuí

Projeto da disciplina de Ciência de Dados: criação do banco MySQL, carga e validação das fontes, preparação com Pandas e visualização com Matplotlib e Seaborn. O acesso ao banco utiliza **mysql-connector-python**, seguindo o padrão de conexão e cursor apresentado em aula.

O recorte considera os procedimentos registrados em estabelecimentos de **Ijuí/RS**, código `431020`, inclusive os realizados para moradores de outros municípios. Uma linha do SIA/SUS é um registro de produção: **não equivale necessariamente a uma pessoa, consulta ou procedimento individual**. Por isso, o trabalho distingue contagem de registros, quantidade apresentada e quantidade aprovada.

## Duas pastas de entrega

Mantenha esta disposição para executar:

```text
T3_Entrega_Organizada/
├── projeto/    scripts, notebooks, dados agregados, gráficos e documentação
└── base/       ZIPs originais, DBC/DBF, CSVs de carga e exportação individual
```

Entre em `projeto/` para executar os comandos deste README. O Compose monta a pasta vizinha `base/` em `/trabalho/dados` dentro do contêiner. Por isso, os scripts SQL/Python continuam usando `dados/...` internamente. No computador, os arquivos grandes ficam somente em `base/`.

Publique `projeto/` como repositório GitHub. A pasta `base/` é distribuída separadamente; os ZIPs originais de `base/arquivos/` bastam para reconstruir os DBFs, CSVs e o banco com os scripts. Não é necessário publicar todas as representações dos mesmos dados. `.env` é uma configuração local ignorada pelo Git; use `.env.example` em uma nova instalação.

## O que foi entregue

| Etapa | Arquivos e resultado |
|---|---|
| Encontro 1: banco e carga | `preparar.py`, `dbf_utils.py`, `sql/`, `configurar_view.py`: tabelas, CSVs, índices, dimensão temporal e view |
| Encontro 2: exploração e preparação | `encontro2/segunda_entrega.ipynb` e `analise.py`: DataFrames, tipos, ausências e indicadores |
| Encontro 3: análise visual | `encontro3_completo/Encontro_3_Analises_Estrategicas_SIASUS.ipynb`, `apoio.py` e `analises_encontro3.py` |
| Encontro 4: apresentação e reprodução | Este README, scripts de execução, resultados e apresentação HTML |

As cinco atividades do encontro 3 aparecem no notebook: escolha dos indicadores, construção dos gráficos, justificativa das representações, comparação dos resultados e interpretação. São analisados procedimentos, estabelecimentos, sexo e idade, diagnósticos, origem dos pacientes, valores financeiros e áreas críticas. Há também verificações de qualidade, concentração da produção e cobertura temporal.

## Fontes e períodos

| Fonte fornecida pelo professor | Uso | Período / limite |
|---|---|---|
| `PARS2608.dbc`, dentro do ZIP da aula de 09/11/2026 | Produção ambulatorial SIA/SUS do Rio Grande do Sul | Movimento `PA_MVM = 202608`, agosto de 2026 |
| `base-territorial.zip`, pasta `04-base_territorial_abr26` | Municípios e relações territoriais | Abril de 2026 |
| `TAB_SIA.zip`: CADGERRS, TB_SIGTAW, CBO e S_CID | Estabelecimentos, procedimentos, ocupações e CID | Versão entregue na disciplina; data de atualização dos cadastros não confirmada |
| `04-gera-dimtempo-mysql.sql` e exemplos Python do professor | Referência para a dimensão temporal, Pandas e gráficos | Material didático; não constitui uma série de produção |

A origem institucional dos dados é o SIA/SUS/DATASUS, conforme o material da disciplina. Os arquivos efetivamente usados são identificados pelo nome e SHA-256 em `dados/fontes.json`. Veja `dados/README.md` para obtê-los; os ZIPs grandes não estão no GitHub. As referências dos exemplos usados estão em `encontro3_completo/referencias/`.

**Cobertura temporal:** o arquivo contém competências `PA_CMP` de maio a agosto de 2026, mas todas pertencem ao arquivo de movimento de agosto. Essas competências não representam quatro arquivos mensais completos. A análise principal usa movimento; a comparação por competência é identificada como recorte do mesmo arquivo. Bimestres, trimestres e janelas móveis são apresentados com cobertura incompleta, sem substituir meses ausentes por zero. A dimensão temporal gera um calendário desde 2010; isso não significa que exista produção desde 2010.

## Estrutura

```text
README.md                         documentação principal
compose.yaml, Dockerfile          MySQL e ambiente Python
requirements.txt                  versões do ambiente Python
.env.example                      modelo das credenciais
iniciar.sh                        execução completa
extrair_fontes.py                  conferência SHA-256 e extração
preparar.py, dbf_utils.py          DBF → CSV → MySQL e validações
configurar_view.py                 catálogo CID e view de Ijuí
executar_notebook.py               notebook executado e HTML
sql/                              esquema SIASUS, catálogo CID e view
dados/                            somente instruções e manifesto das fontes
encontro2/                   exploração inicial com Pandas
encontro3_completo/                análise final e apresentação
  resultados/                     tabelas agregadas e interpretações
    graficos/                     gráficos PNG e SVG
  sql/                            dimensão temporal adaptada
docs/                             evidências e versões da execução anterior
relatorios/                       relatórios gerados na execução local
```

## Execução completa em uma nova instalação

Pré-requisitos: Linux com Bash, Python 3.11 ou superior para conferir/extrair os ZIPs, Docker com Compose e acesso à internet para baixar as imagens e bibliotecas na primeira execução. Reserve vários GB livres para DBF, CSV, banco e imagens. O processamento pode levar vários minutos.

1. Baixe ou clone este repositório e entre na pasta do projeto.
2. Mantenha a pasta `base/` ao lado de `projeto/`. Os três ZIPs listados em `dados/README.md` devem estar em `../base/arquivos/` (já estão incluídos nesta organização local).
3. Crie o arquivo de configuração (se `.env` já existir, preserve-o):

   ```bash
   cp .env.example .env
   ```

   Edite `.env` e substitua as duas senhas de exemplo. O usuário é `aluno`; a senha é o valor de `MYSQL_PASSWORD`. A senha administrativa é `MYSQL_ROOT_PASSWORD`. Não publique `.env`.
4. Abra o Docker Desktop ou inicie o Docker Engine e execute:

   ```bash
   bash iniciar.sh
   ```

5. Abra `encontro3_completo/Encontro_3_Apresentacao.html` no navegador. O notebook estará executado e os gráficos/tabelas estarão em `encontro3_completo/resultados/`.

O Compose usa o projeto **t3-siasus**, um volume próprio e a porta **3308**, evitando conflito com a instalação anterior que usava 3307. Para conectar por um cliente MySQL: host `127.0.0.1`, porta `3308`, usuário `aluno`, senha definida no `.env`, banco `siasus`. Dentro dos contêineres, o host é `mysql` e a porta é `3306`.

As senhas do `.env` inicializam o volume novo. Alterar somente esse arquivo depois da criação do banco não altera as senhas que já existem no MySQL.

## Etapas executadas pelo projeto

1. **Conferência das fontes:** valida os hashes dos ZIPs e extrai os arquivos esperados.
2. **Criação e carga:** descompacta DBC para DBF; converte DBFs em CSV UTF-8 com cabeçalho; cria tabelas com tipos derivados dos campos DBF; importa por `LOAD DATA LOCAL INFILE`. CSVs ficam em `../base/convertidos/` no computador (`/trabalho/dados/convertidos/` no contêiner).
3. **Validação:** compara as contagens com o DBF, rejeita avisos de importação e registra hashes em `_cargas`. Uma nova execução confere as tabelas já carregadas e interrompe se encontrar divergência, em vez de apagá-las. Gera `sql/siasus_schema.sql` e `relatorios/validacao.json`.
4. **Relacionamentos:** utiliza CNES, procedimento, ocupação, CID, município do estabelecimento e município de residência. `configurar_view.py` cria `siasus.pa_ijui` e verifica se os joins preservam linhas e totais. O CID mantém comparação sensível a maiúsculas/minúsculas para preservar os códigos distintos da fonte. As tabelas territoriais também são importadas. O modelo físico do SIASUS não impõe todas as chaves estrangeiras do modelo conceitual; a análise valida as chaves dos relacionamentos usados.
5. **Preparação e visualização:** normaliza nomes de colunas, mantém códigos como texto, trata ausências e idades especiais, calcula dinheiro em centavos, agrega indicadores e gera gráficos e interpretações. A dimensão temporal completa é criada a partir da adaptação do SQL do professor.


## Executar novamente ou usar o banco existente

Para iniciar o banco já criado por este pacote:

```bash
docker compose up -d --wait mysql
```

Para executar somente a análise final e atualizar o HTML:

```bash
export LOCAL_UID="$(id -u)" LOCAL_GID="$(id -g)"
docker compose run --rm -T python python executar_notebook.py
```

Para executar a exploração do encontro 2:

```bash
docker compose run --rm -T python python encontro2/executar_notebook.py
```

Para consultar SQL interativamente:

```bash
docker compose exec mysql mysql -u aluno -p siasus
```

Digite a senha quando solicitada. Exemplo de consulta:

```sql
SELECT COUNT(*) FROM pars;
SELECT COUNT(*) FROM pa_ijui;
SELECT * FROM pa_ijui LIMIT 5;
```

Para aproveitar a instalação anterior na porta 3307, **não é necessário importar novamente**. Com as dependências de análise instaladas no ambiente do Jupyter/VS Code, configure `DB_HOST=127.0.0.1`, `DB_PORT=3307`, `DB_USER=aluno` e `DB_PASSWORD` com a senha daquele banco. Abra o notebook final com a pasta `encontro3_completo` como diretório de trabalho e execute todas as células em ordem. O banco precisa conter as tabelas auxiliares e o catálogo CID. O notebook não depende da view para carregar os dados: consulta as tabelas e valida os joins em Pandas.

Para parar o ambiente do pacote preservando os dados:

```bash
docker compose stop
```

## Resultados de referência

Na execução sobre as fontes da disciplina:

- `pars`: **4.040.363** registros; recorte de Ijuí: **75.192** registros.
- Quantidade apresentada: **437.816**; quantidade aprovada: **339.798**.
- Valor apresentado: **R$ 5.676.178,26**; aprovado: **R$ 5.341.587,00**.
- Diferença financeira: **R$ 334.591,26**.

Os scripts de `testes/` verificam caracteres especiais no CSV e os totais de referência. Os relatórios verificam se a preparação e os relacionamentos preservam os totais obtidos diretamente no SQL. Os gráficos e tabelas já incluídos permitem consultar os resultados sem instalar o banco.

## Reprodutibilidade e limites

- **Dados identificados:** os hashes dos três ZIPs fixam as fontes utilizadas. Arquivos diferentes interrompem a extração. Os hashes dos DBFs e as contagens ficam no relatório da carga.
- **Código e ordem explícitos:** `iniciar.sh` reúne extração, banco, CSV, carga, view e notebook. As células são executadas em ordem e erros interrompem o processo.
- **Ambiente:** Docker utiliza Python 3.12 e MySQL 8.4; as dependências diretas estão fixadas em `requirements.txt`. Ao concluir, são registrados `pip freeze` e os identificadores das imagens em `relatorios/`. As tags das imagens e dependências transitivas podem mudar; portanto, isto não garante uma reprodução binária idêntica. `docs/requirements-lock-validado.txt` registra também todas as versões instaladas no teste deste pacote, e `docs/imagens-validadas.json` registra as imagens utilizadas. `docs/versoes_analise_anterior.txt` documenta o ambiente da análise entregue anteriormente.
- **Resultados comparáveis:** use as contagens e valores acima, os relatórios JSON e os CSVs agregados. Metadados de execução, versões e a extensão do calendário até a data atual podem variar sem alterar os totais da produção.
- **Qualidade:** repetições completas são sinalizadas, mas não excluídas automaticamente: a fonte não oferece uma chave individual suficiente para concluir que sejam erros. Ausências de diagnóstico e códigos especiais de idade/sexo são apresentados explicitamente.
- **Interpretação:** os números não representam pacientes únicos, prevalência de doenças ou demanda total do município. Diferença entre apresentado e aprovado não identifica, isoladamente, sua causa administrativa. A classificação de áreas críticas usa regras exploratórias por descrição/ocupação; a identificação de UBS pelo nome pode ser incompleta. As regras e sua auditoria aparecem no notebook e nos resultados.
- **Evidência de execução:** consulte `docs/VERIFICACAO.md`. Relatórios com prefixo `execucao_anterior_` documentam o trabalho anterior, e não uma execução nova do pacote.

## Publicar no GitHub

Crie um repositório vazio no GitHub. Na pasta deste projeto, execute:

```bash
git init
git add .
git status --short
git commit -m "Entrega final T3: SIASUS, análises e reprodução"
git branch -M main
git remote add origin URL_DO_SEU_REPOSITORIO
git push -u origin main
```

Substitua `URL_DO_SEU_REPOSITORIO` pela URL real. Confira no `git status` que `.env`, dados brutos e CSVs grandes não foram incluídos; o `.gitignore` já os exclui. Depois, entregue ao professor o link do repositório. Este pacote foi preparado localmente; a publicação deve ser feita na sua conta.
