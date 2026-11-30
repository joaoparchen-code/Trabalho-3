"""Converte e confere o arquivo grande sem alterar bancos já carregados."""
import csv
import hashlib
import json
import os
from itertools import zip_longest
from pathlib import Path
from dbf_utils import header, rows, to_csv, csv_load_sql

ROOT = Path(__file__).resolve().parent
os.chdir(ROOT)
source = Path('dados/convertidos/PARS2608.dbf')
target = source.with_suffix('.csv')
expected, _, _, fields = header(source)
count = to_csv(source, target)
checked = 0
with target.open(encoding='utf-8', newline='') as f:
    reader = csv.reader(f)
    assert next(reader) == [field[0] for field in fields]
    for checked, (original, converted) in enumerate(zip_longest(rows(source),reader),1):
        assert original is not None and converted is not None, f'Contagem divergente: {checked}'
        assert ['' if value is None else value for value in original] == converted, f'Divergência no registro {checked}'
        if checked % 1000000 == 0:
            print(f'{checked:,} registros CSV conferidos campo a campo',flush=True)
assert count == checked
with target.open('rb') as f:
    digest = hashlib.file_digest(f,'sha256').hexdigest()
report = {'arquivo':str(target),'formato':'CSV','encoding':'UTF-8','separador':',',
    'cabecalho':True,'registros':count,'campos':len(fields),'registros_cabecalho_dbf':expected,
    'validacao':'Todos os campos comparados com o DBF original', 'sha256':digest,
    'carga_mysql':'Este script verifica somente a conversão CSV. A carga e sua validação são realizadas por preparar.py.'}
Path('relatorios/validacao_csv.json').write_text(json.dumps(report,ensure_ascii=False,indent=2))
sql = '-- Execute somente em tabela vazia. O banco atual já está carregado.\n'
sql += '-- No Docker Python, o caminho é /trabalho/dados/convertidos/PARS2608.csv.\n'
sql += csv_load_sql('siasus.pars',fields).replace('%s',"'/trabalho/dados/convertidos/PARS2608.csv'")+ ';\n'
Path('sql/importar_pars_csv.sql').write_text(sql)
print(f'CSV pronto e validado: {target}; {count:,} registros; {len(fields)} campos.',flush=True)
