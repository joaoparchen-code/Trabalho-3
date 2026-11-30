"""Contagens e totais esperados para os arquivos identificados em dados/fontes.json."""
import os
from decimal import Decimal
import mysql.connector
with mysql.connector.connect(host=os.environ['DB_HOST'],port=int(os.environ['DB_PORT']),user=os.environ['DB_USER'],password=os.environ['DB_PASSWORD'],database='siasus') as connection:
    with connection.cursor() as cursor:
        cursor.execute('SELECT COUNT(*) FROM pars')
        assert cursor.fetchone()[0]==4040363, 'Contagem da base estadual divergiu'
        cursor.execute('SELECT COUNT(*),SUM(pa_qtdpro),SUM(pa_qtdapr),SUM(pa_valpro),SUM(pa_valapr) FROM pa_ijui')
        expected=(75192,437816,339798,Decimal('5676178.26'),Decimal('5341587.00'))
        actual=cursor.fetchone()
        assert actual==expected, f'Totais divergentes: {actual}'
print('Contagens e totais financeiros conferem com os resultados de referência.')
