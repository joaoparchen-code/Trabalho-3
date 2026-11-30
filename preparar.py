import json, os, hashlib
from pathlib import Path
from datetime import datetime, timezone
import mysql.connector
import datasus_dbc
from dbf_utils import header, sqltype, to_csv, csv_load_sql

ROOT = Path(__file__).resolve().parent
os.chdir(ROOT)
Path('relatorios').mkdir(exist_ok=True)
Path('dados/convertidos').mkdir(exist_ok=True)
conn = mysql.connector.connect(host=os.getenv('DB_HOST','mysql'), user='root',
    password=os.environ['DB_ROOT_PASSWORD'], allow_local_infile=True, charset='utf8mb4')
c = conn.cursor()
report = {'data_utc': datetime.now(timezone.utc).isoformat(), 'siasus': {}}

def scalar(sql):
    c.execute(sql); return c.fetchone()[0]

def exists(db, table):
    c.execute('SELECT COUNT(*) FROM information_schema.tables WHERE table_schema=%s AND table_name=%s',(db,table))
    return bool(c.fetchone()[0])

c.execute('CREATE DATABASE IF NOT EXISTS siasus CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci')
c.execute("GRANT ALL PRIVILEGES ON siasus.* TO 'aluno'@'%'")

sources = sorted(Path('dados/04-base_territorial_abr26').glob('*.dbf'))
sources += [Path('dados/TAB_SIA/DBF')/n for n in ('CADGERRS.dbf','TB_SIGTAW.dbf','CBO.dbf')]
dbc = next(Path('dados').rglob('PARS2608.dbc'))
dbf = Path('dados/convertidos/PARS2608.dbf')
if not dbf.exists():
    print('Descompactando PARS2608.dbc...',flush=True)
    tmp = dbf.with_suffix('.tmp')
    datasus_dbc.decompress(str(dbc),str(tmp))
    n, off, size, fields = header(tmp)
    if tmp.stat().st_size < off+n*size: raise RuntimeError('Descompactação incompleta')
    tmp.replace(dbf)
sources.append(dbf)
c.execute('USE siasus')
c.execute('CREATE TABLE IF NOT EXISTS _cargas (tabela VARCHAR(64) PRIMARY KEY, sha256 CHAR(64) NOT NULL, registros BIGINT NOT NULL)')
all_ddl = []
for source in sources:
    table = 'pars' if source==dbf else source.stem.lower()
    count, offset, size, fields = header(source)
    with source.open('rb') as f: digest=hashlib.file_digest(f,'sha256').hexdigest()
    c.execute('SELECT sha256, registros FROM _cargas WHERE tabela=%s',(table,)); loaded=c.fetchone()
    ddl = f'CREATE TABLE siasus.{table} ('+', '.join(f'{f[0]} {sqltype(f)} NULL' for f in fields)+') ENGINE=InnoDB;'
    all_ddl.append(ddl)
    if loaded:
        actual=scalar(f'SELECT COUNT(*) FROM {table}')
        if loaded != (digest,actual): raise RuntimeError(f'{table}: fonte ou quantidade mudou. Dados preservados; revisar antes de recarregar.')
        report['siasus'][table]={'registros':actual,'fonte':str(source),'sha256':digest}
        continue
    if exists('siasus',table): raise RuntimeError(f'Tabela existente sem validação: {table}. Revisar manualmente.')
    csv_path = Path('dados/convertidos')/('PARS2608.csv' if table == 'pars' else table+'.csv')
    print(f'Convertendo {source.name}: {count:,} registros no cabeçalho',flush=True)
    active = to_csv(source,csv_path)
    stage='_carga_'+table
    c.execute(f'DROP TABLE IF EXISTS {stage}')
    c.execute(ddl.replace(f'siasus.{table}',stage))
    load = csv_load_sql(stage, fields)
    print(f'Importando {table} no MySQL...',flush=True)
    c.execute(load,(str(csv_path.resolve()),))
    c.execute('SHOW COUNT(*) WARNINGS'); warnings=c.fetchone()[0]
    if warnings:
        c.execute('SHOW WARNINGS LIMIT 10'); raise RuntimeError(f'Avisos na carga de {table}: {c.fetchall()}')
    actual=scalar(f'SELECT COUNT(*) FROM {stage}')
    if actual != active: raise RuntimeError(f'{table}: contagem divergente {actual} != {active}')
    conn.commit()
    c.execute(f'RENAME TABLE {stage} TO {table}')
    c.execute('INSERT INTO _cargas VALUES (%s,%s,%s)',(table,digest,actual)); conn.commit()
    report['siasus'][table]={'registros':actual,'registros_cabecalho':count,'excluidos_dbf':count-active,'fonte':str(source),'sha256':digest}
    # CSV preservado para apresentação e reprodução da carga.
    print(f'{table}: {actual:,} registros validados',flush=True)
Path('sql/siasus_schema.sql').write_text(chr(10).join(all_ddl),encoding='utf8')
for table, column in [('pars','PA_UFMUN'),('pars','PA_CMP'),('pars','PA_MUNPCN'),('pars','PA_CODUNI'),('pars','PA_PROC_ID'),('tb_municip','CO_MUNICIP'),('cadgerrs','CNES'),('tb_sigtaw','IP_COD')]:
    idx='idx_'+column.lower()
    c.execute('SELECT COUNT(*) FROM information_schema.statistics WHERE table_schema=%s AND table_name=%s AND index_name=%s',('siasus',table,idx))
    if not c.fetchone()[0]: c.execute(f'CREATE INDEX {idx} ON {table} ({column})')
c.execute('CREATE TABLE IF NOT EXISTS dimtempo (competencia CHAR(6) PRIMARY KEY, ano INT, mes INT, bimestre INT, trimestre INT)')
c.execute("INSERT IGNORE INTO dimtempo SELECT DISTINCT PA_CMP, CAST(LEFT(PA_CMP,4) AS UNSIGNED), CAST(RIGHT(PA_CMP,2) AS UNSIGNED), CEIL(CAST(RIGHT(PA_CMP,2) AS UNSIGNED)/2), CEIL(CAST(RIGHT(PA_CMP,2) AS UNSIGNED)/3) FROM pars WHERE PA_CMP REGEXP '^[0-9]{4}(0[1-9]|1[0-2])$'")
c.execute("INSERT IGNORE INTO dimtempo SELECT DISTINCT PA_MVM, CAST(LEFT(PA_MVM,4) AS UNSIGNED), CAST(RIGHT(PA_MVM,2) AS UNSIGNED), CEIL(CAST(RIGHT(PA_MVM,2) AS UNSIGNED)/2), CEIL(CAST(RIGHT(PA_MVM,2) AS UNSIGNED)/3) FROM pars WHERE PA_MVM REGEXP '^[0-9]{4}(0[1-9]|1[0-2])$'")
conn.commit()
c.execute('SELECT PA_CMP, COUNT(*) FROM pars GROUP BY PA_CMP ORDER BY PA_CMP');report['competencias']=c.fetchall()
c.execute("SELECT CO_MUNICIP,DS_NOME FROM tb_municip WHERE CO_MUNICIP='431020'");report['municipio_ijui']=c.fetchall()
report['status']='Carga e contagens verificadas no MySQL'
Path('relatorios/validacao.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf8')
c.close();conn.close()
print('SIASUS carregado e validado.',flush=True)
