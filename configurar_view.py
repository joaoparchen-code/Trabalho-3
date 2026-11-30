"""Carrega o catálogo CID fornecido e configura a view compatível com siasus."""
import os,json
from pathlib import Path
from decimal import Decimal
from mysql.connector import connect
root=Path(__file__).resolve().parent
with connect(host=os.getenv('DB_HOST','127.0.0.1'),port=int(os.getenv('DB_PORT','3307')),
             user=os.getenv('DB_USER','aluno'),password=os.environ['DB_PASSWORD'],database='siasus') as connection:
    with connection.cursor() as cursor:
        for table,key in [('cadgerrs','CNES'),('tb_sigtaw','IP_COD'),('cbo','CBO'),('tb_municip','CO_MUNICIP')]:
            cursor.execute(f'SELECT COUNT(*) FROM (SELECT {key} FROM {table} WHERE {key} IS NOT NULL GROUP BY {key} HAVING COUNT(*)>1) d')
            if cursor.fetchone()[0]:raise RuntimeError(f'Chaves duplicadas em {table}; view não alterada.')
        cursor.execute("SELECT COUNT(*) FROM pars p LEFT JOIN dimtempo d ON p.PA_MVM=d.competencia WHERE p.PA_UFMUN='431020' AND d.competencia IS NULL")
        if cursor.fetchone()[0]:raise RuntimeError('Há meses de movimento ausentes na dimtempo; revisar antes de criar a view.')
        for name in ['carregar_cid.sql','view_pa_ijui.sql']:
            cursor.execute((root/'sql'/name).read_text())
            while True:
                if cursor.with_rows:cursor.fetchall()
                if not cursor.nextset():break
            connection.commit()
        cursor.execute("SELECT COUNT(*), SUM(PA_QTDPRO),SUM(PA_QTDAPR),SUM(PA_VALPRO),SUM(PA_VALAPR) FROM pars WHERE PA_UFMUN='431020'")
        base=cursor.fetchone()
        cursor.execute('SELECT COUNT(*),SUM(pa_qtdpro),SUM(pa_qtdapr),SUM(pa_valpro),SUM(pa_valapr) FROM pa_ijui')
        view=cursor.fetchone()
        if base!=view:raise RuntimeError(f'Divergência entre base e view: {base} != {view}')
        cursor.execute('SELECT COUNT(*) FROM cid');cid_count=cursor.fetchone()[0]
        if cid_count != 14705:raise RuntimeError(f'Catálogo CID incompleto: {cid_count}')
        cursor.execute('SELECT SUM(Diagnostico IS NULL),SUM(Procedimento IS NULL),SUM(Estabelecimento IS NULL),SUM(Ocupacao IS NULL),SUM(MunicipioPaciente IS NULL),SUM(Ano IS NULL) FROM pa_ijui')
        missing=dict(zip(['diagnostico','procedimento','estabelecimento','ocupacao','municipio_paciente','ano'],map(int,cursor.fetchone())))
        cursor.execute('SELECT DISTINCT Ano,Mes,AnoBimestre,AnoTrimestre FROM pa_ijui');tempo=cursor.fetchall()
        result={'view':'siasus.pa_ijui','registros':view[0],'cid_registros':cid_count,'contagens_e_totais_iguais_a_pars':True,'sem_correspondencia':missing,'tempo_movimento':tempo}
        (root/'relatorios/validacao_view.json').write_text(json.dumps(result,ensure_ascii=False,indent=2))
        print(json.dumps(result,ensure_ascii=False,indent=2))
