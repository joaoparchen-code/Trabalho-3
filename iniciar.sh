#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "$0")"
export LOCAL_UID="$(id -u)" LOCAL_GID="$(id -g)"
if [[ ! -f .env ]]; then
  echo 'Crie .env a partir de .env.example e defina as duas senhas antes de continuar.' >&2
  exit 1
fi
mkdir -p relatorios
exec > >(tee -a relatorios/execucao.log) 2>&1
python3 extrair_fontes.py
docker compose up -d --wait --wait-timeout 300 mysql
docker compose build python
docker compose run --rm -T python python preparar.py
docker compose run --rm -T python python configurar_view.py
docker compose run --rm -T python python testes/verificar_csv.py
docker compose run --rm -T python python testes/verificar_resultados.py
docker compose run --rm -T python python executar_notebook.py
docker compose run --rm -T python pip freeze > relatorios/versoes-executadas.txt
docker compose images --format json > relatorios/imagens.json
echo 'Concluído: abra encontro3_completo/Encontro_3_Apresentacao.html.'
