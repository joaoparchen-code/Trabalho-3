"""Funções auxiliares do notebook: MySQL, preparação e gráficos exportáveis."""
import os, re, unicodedata, textwrap
from pathlib import Path
from decimal import Decimal
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from matplotlib.ticker import FuncFormatter
from mysql.connector import connect, Error

ROOT = Path(__file__).resolve().parent
OUT = ROOT/'resultados'
FIG = OUT/'graficos'
for folder in (OUT,FIG):folder.mkdir(parents=True,exist_ok=True)


def abrir_conexao():
    config={}
    for folder in [ROOT,*ROOT.parents]:
        f=folder/'.env'
        if f.is_file():
            config=dict(line.split('=',1) for line in f.read_text().splitlines() if '=' in line and not line.startswith('#'))
            break
    password=os.getenv('DB_PASSWORD') or config.get('MYSQL_PASSWORD')
    if not password:
        from getpass import getpass
        password=getpass('Senha MySQL (aluno): ')
    return connect(host=os.getenv('DB_HOST','127.0.0.1'),port=int(os.getenv('DB_PORT',config.get('MYSQL_PORT','3308'))),
                   user=os.getenv('DB_USER','aluno'),password=password,database='siasus',charset='utf8mb4',connection_timeout=15)


def consultar(connection, sql, params=None):
    with connection.cursor() as cursor:
        cursor.execute(sql,params)
        return pd.DataFrame.from_records(cursor.fetchall(),columns=cursor.column_names)


def criar_dimtempo(connection):
    with connection.cursor() as cursor:
        cursor.execute((ROOT/'sql/04-gera-dimtempo-mysql_adaptado.sql').read_text())
        while True:
            if cursor.with_rows:cursor.fetchall()
            if not cursor.nextset():break
    connection.commit()
    return consultar(connection,'SELECT * FROM dimtempo_encontro3 ORDER BY di')


def carregar(connection):
    bruto=consultar(connection,'SELECT * FROM pars WHERE PA_UFMUN=%s',('431020',))
    bruto.columns=bruto.columns.str.lower()
    dimensoes={
        'estabelecimento':consultar(connection,'SELECT CNES, FANTASIA FROM cadgerrs'),
        'procedimento':consultar(connection,'SELECT IP_COD, IP_DSCR FROM tb_sigtaw'),
        'ocupacao':consultar(connection,'SELECT CBO, DS_CBO FROM cbo'),
        'cid':consultar(connection,'SELECT cd_cod, cd_descr FROM cid'),
        'municipio':consultar(connection,'SELECT CO_MUNICIP, DS_NOME, CO_TIPO FROM tb_municip'),
    }
    controle=consultar(connection,"SELECT COUNT(*) registros,SUM(PA_QTDPRO) qtdpro,SUM(PA_QTDAPR) qtdapr,SUM(PA_VALPRO) valpro,SUM(PA_VALAPR) valapr FROM pars WHERE PA_UFMUN='431020'")
    movimentos=consultar(connection,'SELECT PA_MVM movimento,COUNT(*) registros FROM pars GROUP BY PA_MVM ORDER BY PA_MVM')
    return bruto,dimensoes,controle,movimentos


def normalizar(s):
    return s.fillna('').astype(str).map(lambda v:unicodedata.normalize('NFKD',v).encode('ascii','ignore').decode().upper())


def selecionar(condicoes, escolhas, default):
    return np.select([c.fillna(False).to_numpy(dtype=bool) for c in condicoes], escolhas, default=default)


def preparar(bruto,dims,dimtempo):
    if bruto.empty:raise ValueError('Recorte de Ijuí vazio.')
    df=bruto.copy()
    for col in df.select_dtypes(include=['object','string']).columns:
        df[col]=df[col].astype('string').str.strip().replace('',pd.NA)
    for col in ['pa_qtdpro','pa_qtdapr']:
        df[col]=pd.to_numeric(df[col],errors='raise').astype('Int64')
    for col in ['pa_valpro','pa_valapr']:
        def cent(v):
            if pd.isna(v):return pd.NA
            n=Decimal(str(v))*100
            if n!=n.to_integral_value():raise ValueError('Valor com mais de duas casas decimais')
            return int(n)
        df[col+'_centavos']=df[col].map(cent).astype('Int64')
        df[col]=df[col+'_centavos'].astype('Float64')/100
    for key, left, right, name in [('estabelecimento','pa_coduni','CNES','FANTASIA'),('procedimento','pa_proc_id','IP_COD','IP_DSCR'),('ocupacao','pa_cbocod','CBO','DS_CBO'),('cid','pa_cidpri','cd_cod','cd_descr')]:
        dim=dims[key].copy();dim.columns=dim.columns.str.lower();right=right.lower();name=name.lower()
        dim[right]=dim[right].astype('string').str.strip()
        if dim[right].duplicated().any():raise ValueError(f'Chaves repetidas em {key}')
        df=df.merge(dim.rename(columns={right:left,name:('diagnostico' if key=='cid' else key)}),on=left,how='left',validate='many_to_one')
    mun=dims['municipio'].copy();mun.columns=mun.columns.str.lower()
    if mun['co_municip'].duplicated().any():raise ValueError('Municípios com chave repetida')
    df=df.merge(mun.rename(columns={'co_municip':'pa_munpcn','ds_nome':'municipio_paciente','co_tipo':'tipo_municipio'}),on='pa_munpcn',how='left',validate='many_to_one')
    dim=dimtempo[['anomes','ano','mes','anobi','anotri','bimestre','trimestre']].copy()
    df=df.merge(dim.rename(columns={'anomes':'pa_mvm'}),on='pa_mvm',how='left',validate='many_to_one')
    if df['ano'].isna().any():raise ValueError('Tabela temporal não cobre todos os meses de movimento')
    df['movimento']=pd.to_datetime(df['pa_mvm'],format='%Y%m',errors='coerce')
    df['competencia']=pd.to_datetime(df['pa_cmp'],format='%Y%m',errors='coerce')
    idade=pd.to_numeric(df['pa_idade'],errors='coerce')
    df['idade_anos']=idade.where(idade.between(0,130)).astype('Int64')
    df['sexo']=df['pa_sexo'].map({'M':'Masculino','F':'Feminino','0':'Não exigido'}).fillna('Ausente/outro código')
    df['faixa_etaria']=pd.cut(df['idade_anos'].astype(float),[-1,17,39,59,79,130],labels=['0–17','18–39','40–59','60–79','80–130']).astype('string').fillna('Não disponível')
    desconhecido=df['municipio_paciente'].isna() | normalizar(df['municipio_paciente']).str.contains('IGNORAD') | df['tipo_municipio'].eq('IGNR')
    df['origem']=selecionar([desconhecido.fillna(True),df['pa_munpcn'].eq('431020').fillna(False)],['Não identificada','Ijuí'],default='Outros municípios')
    df['estabelecimento_rotulo']=df['estabelecimento'].fillna('Sem descrição')+' ['+df['pa_coduni'].fillna('?')+']'
    df['procedimento_rotulo']=df['procedimento'].fillna('Sem descrição')+' ['+df['pa_proc_id'].fillna('?')+']'
    df['cid_informado']=df['pa_cidpri'].notna() & ~df['pa_cidpri'].isin(['0000','0'])
    df['diagnostico_rotulo']=df['diagnostico'].fillna('Sem descrição no catálogo')+' ['+df['pa_cidpri'].fillna('?')+']'
    # Triagem exploratória auditável por descrição; não é classificação oficial de especialidade.
    proc=normalizar(df['procedimento']);ocup=normalizar(df['ocupacao']);est=normalizar(df['estabelecimento'])
    df['quimioterapia']=proc.str.contains('QUIMIOTERAP',regex=True)
    df['radioterapia']=proc.str.contains('RADIOTERAP',regex=True)
    df['saude_mental']=proc.str.contains('PSIQUI|PSICOLOG|PSICOSSOCIAL|SAUDE MENTAL') | ocup.str.contains('PSIQUI|PSICOLOG')
    df['ubs_identificada']=est.str.contains(r'\bUBS\b|UNIDADE BASICA|\bESF\b|ESTRATEGIA SAUDE|POSTO DE SAUDE')
    df['atencao_basica']=df['ubs_identificada'] | proc.str.contains('ATENCAO PRIMARIA|ATENCAO BASICA|CONSULTA BASICA')
    imagem=proc.str.contains('RADIOGRAF|ULTRASS|TOMOGRAF|RESSONANC|MAMOGRAF|CINTILOGRAF')
    consulta=proc.str.contains('CONSULTA')
    df['perfil_procedimento']=selecionar([df['quimioterapia'],df['radioterapia'],df['saude_mental'],imagem,df['atencao_basica'],consulta],['Quimioterapia','Radioterapia','Saúde mental (triagem)','Exames de imagem (triagem)','Atenção básica (triagem)','Outras consultas'],default='Outros procedimentos')
    cid=df['pa_cidpri'].fillna('').str.upper()
    df['grupo_diagnostico']=selecionar([cid.str.match(r'^I1[0-5]'),cid.str.match(r'^E1[0-4]'),cid.str.match(r'^C[0-9]'),cid.str.match(r'^F[0-9]')],['Hipertensão (I10–I15)','Diabetes (E10–E14)','Neoplasias malignas (C00–C97)','Transtornos mentais (cap. F)'],default='Outros/sem informação')
    assert len(df)==len(bruto),'Relacionamento multiplicou registros'
    return df


def agregar(df, by):
    result=df.groupby(by,dropna=False,observed=True).agg(
        registros=('pa_qtdpro','size'),qtd_produzida=('pa_qtdpro',lambda s:s.sum(min_count=1)),
        qtd_aprovada=('pa_qtdapr',lambda s:s.sum(min_count=1)),
        cent_produzido=('pa_valpro_centavos',lambda s:s.sum(min_count=1)),
        cent_aprovado=('pa_valapr_centavos',lambda s:s.sum(min_count=1))).reset_index()
    result['valor_produzido']=result['cent_produzido'].astype(float)/100
    result['valor_aprovado']=result['cent_aprovado'].astype(float)/100
    result['diferenca_qtd']=result['qtd_produzida']-result['qtd_aprovada']
    result['diferenca_reais']=(result['cent_produzido']-result['cent_aprovado']).astype(float)/100
    result['aprovacao_qtd_pct']=100*result['qtd_aprovada']/result['qtd_produzida'].replace(0,np.nan)
    result['aprovacao_valor_pct']=100*result['valor_aprovado']/result['valor_produzido'].replace(0,np.nan)
    result['valor_medio_aprovado']=result['valor_aprovado']/result['qtd_aprovada'].replace(0,np.nan)
    return result


def salvar_tabela(df,nome):
    df.to_csv(OUT/(nome+'.csv'),index=False)
    return df


def numero(value,casas=0):
    if pd.isna(value):return 'não disponível'
    return f'{float(value):,.{casas}f}'.replace(',','@').replace('.',',').replace('@','.')


def finalizar(fig,nome):
    fig.savefig(FIG/(nome+'.png'),dpi=160,bbox_inches='tight',facecolor='white')
    fig.savefig(FIG/(nome+'.svg'),bbox_inches='tight',facecolor='white')
    plt.show();plt.close(fig)


def barras(df,label,values,legendas,titulo,nome,unidade='Quantidade de procedimentos',n=10):
    dados=df.sort_values(values[-1],ascending=False).head(n).iloc[::-1].copy()
    fig,ax=plt.subplots(figsize=(12,max(4,0.7*len(dados)+1.6)),layout='constrained')
    y=np.arange(len(dados));height=0.76/len(values)
    cores=['#4C78A8','#20A387','#E07A38']
    for i,(v,legend) in enumerate(zip(values,legendas)):
        ax.barh(y+(i-(len(values)-1)/2)*height,dados[v].fillna(0).astype(float),height=height,label=legend,color=cores[i%len(cores)])
    ax.set_yticks(y,['\n'.join(textwrap.wrap(str(x),48)) for x in dados[label]])
    ax.set_xlabel(unidade);ax.set_title(titulo,loc='left',fontweight='bold',pad=15)
    ax.xaxis.set_major_formatter(FuncFormatter(lambda x,pos:numero(x)))
    ax.legend(loc='lower right');ax.grid(axis='x',alpha=.2);ax.set_axisbelow(True)
    finalizar(fig,nome)
