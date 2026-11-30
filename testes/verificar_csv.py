"""Verifica vírgulas, aspas, acentos e vazios em uma tabela temporária do MySQL."""
import csv,os,sys,tempfile
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from dbf_utils import csv_load_sql
import mysql.connector
values=[['001','Ijuí, RS'],['002','Texto com "aspas"'],['003','linha\nseguinte'],['004',r'barra\texto'],['005',None]]
with tempfile.TemporaryDirectory() as directory:
    path=Path(directory)/'amostra.csv'
    with path.open('w',encoding='utf8',newline='') as f:
        writer=csv.writer(f,lineterminator='\n');writer.writerow(['codigo','descricao']);writer.writerows(values)
    with mysql.connector.connect(host=os.environ['DB_HOST'],port=int(os.environ['DB_PORT']),user=os.environ['DB_USER'],password=os.environ['DB_PASSWORD'],database='siasus',allow_local_infile=True) as connection:
        with connection.cursor() as cursor:
            cursor.execute('CREATE TEMPORARY TABLE teste_csv (codigo VARCHAR(3), descricao VARCHAR(100))')
            cursor.execute(csv_load_sql('teste_csv',[('codigo','C',3,0),('descricao','C',100,0)]),(str(path),))
            cursor.execute('SHOW COUNT(*) WARNINGS');assert cursor.fetchone()[0]==0
            cursor.execute('SELECT codigo,descricao FROM teste_csv ORDER BY codigo')
            assert cursor.fetchall()==[tuple(row) for row in values]
print('CSV → MySQL: vírgulas, aspas, acentos, quebras de linha, barras e NULL preservados.')
