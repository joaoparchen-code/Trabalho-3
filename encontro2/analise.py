"""Entrega 2: conexão MySQL, DataFrames, exploração e preparação do SIASUS."""
import json
import os
from pathlib import Path
import pandas as pd
from mysql.connector import connect, Error

ROOT = Path(__file__).resolve().parent
MUNICIPIO = '431020'
QUANTIDADES = ['PA_QTDPRO', 'PA_QTDAPR']
VALORES = ['PA_VALPRO', 'PA_VALAPR']



def abrir_conexao():
    """Prioriza variáveis do Docker; no Jupyter, lê o .env do projeto."""
    config = {}
    env_file = ROOT.parent / '.env'
    if env_file.is_file():
        for line in env_file.read_text(encoding='utf-8').splitlines():
            line = line.strip()
            if not line or line.startswith('#') or '=' not in line:
                continue
            key, value = line.split('=', 1)
            value = value.strip()
            if len(value) >= 2 and value[0] == value[-1] and value[0] in ('"', "'"):
                value = value[1:-1]
            config[key.strip()] = value
    password = os.getenv('DB_PASSWORD') or config.get('MYSQL_PASSWORD')
    if not password:
        from getpass import getpass
        password = getpass('Senha MySQL (aluno): ')
    return connect(
        host=os.getenv('DB_HOST', '127.0.0.1'),
        port=int(os.getenv('DB_PORT', config.get('MYSQL_PORT', '3308'))),
        user=os.getenv('DB_USER', 'aluno'),
        password=password, database='siasus', charset='utf8mb4',
        connection_timeout=15,
    )


def carregar_mysql():
    """Consulta somente leitura; filtra no servidor para limitar o uso de RAM."""
    try:
        # Mesmo conector e padrão de cursor apresentados nos slides.
        with abrir_conexao() as connection:
            with connection.cursor() as cursor:
                cursor.execute("SELECT (SELECT COUNT(*) FROM pars) linhas, (SELECT COUNT(*) FROM information_schema.columns WHERE table_schema='siasus' AND table_name='pars') colunas")
                dimensoes = pd.DataFrame.from_records(
                    cursor.fetchall(), columns=cursor.column_names)
                # O parâmetro é enviado separadamente do SQL, como nos exemplos da aula.
                cursor.execute('SELECT * FROM pars WHERE PA_UFMUN=%s', (MUNICIPIO,))
                bruto = pd.DataFrame.from_records(
                    cursor.fetchall(), columns=cursor.column_names)
        return bruto, dimensoes
    except Error as erro:
        raise RuntimeError('Falha ao consultar o MySQL. Confira o servidor e as credenciais do ambiente.') from erro


def preparar(bruto):
    """Mantém as 62 colunas originais; cria uma cópia e colunas analíticas."""
    df = bruto.copy(deep=True)
    # Não converter códigos em números: CNES, município e procedimento têm zeros à esquerda.
    for col in df.select_dtypes(include=['object', 'string']).columns:
        df[col] = df[col].astype('string').str.strip().replace('', pd.NA)
    for col in QUANTIDADES:
        df[col] = pd.to_numeric(df[col], errors='coerce').astype('Int64')
    # Centavos inteiros evitam somar dinheiro em ponto flutuante.
    from decimal import Decimal, InvalidOperation
    def centavos(value):
        if pd.isna(value): return pd.NA
        try:
            amount = Decimal(str(value)) * 100
            if not amount.is_finite() or amount != amount.to_integral_value(): return pd.NA
            return int(amount)
        except (InvalidOperation, ValueError): return pd.NA
    for col in VALORES:
        df[col + '_CENTAVOS'] = df[col].map(centavos).astype('Int64')
    df['competencia'] = pd.to_datetime(df['PA_CMP'], format='%Y%m', errors='coerce')
    df['ano'] = df['competencia'].dt.year.astype('Int64')
    df['mes'] = df['competencia'].dt.month.astype('Int64')
    df['trimestre'] = df['competencia'].dt.quarter.astype('Int64')
    df['bimestre'] = ((df['mes'] - 1) // 2 + 1).astype('Int64')
    df['sexo_descricao'] = df['PA_SEXO'].map({'M': 'Masculino', 'F': 'Feminino', '0': 'Não exigido'}).fillna('Ausente ou fora do domínio')
    # IDADE.CNV fornecido: 998 = erro; 999 = não exigida, não são idades reais.
    idade = pd.to_numeric(df['PA_IDADE'], errors='coerce')
    df['idade_anos'] = idade.where(idade.between(0, 130)).astype('Int64')
    df['faixa_etaria'] = pd.cut(df['idade_anos'].astype('float64'),
        bins=[-1, 17, 39, 59, 130], labels=['0–17', '18–39', '40–59', '60–130']).astype('string').fillna('Não disponível')
    df['duplicata_aparente'] = bruto.duplicated(keep=False).to_numpy()
    # Duplicação integral não comprova duplicação indevida de produção.
    flags = pd.DataFrame(index=df.index)
    flags['competencia_invalida_ou_ausente'] = df['competencia'].isna()
    flags['sexo_fora_dominio'] = df['PA_SEXO'].notna() & ~df['PA_SEXO'].isin(['M','F','0'])
    flags['idade_erro_998'] = idade.eq(998)
    flags['idade_nao_exigida_999'] = idade.eq(999)
    flags['idade_fora_dominio'] = idade.notna() & ~idade.between(0,130) & ~idade.isin([998,999])
    flags['cid_ausente'] = df['PA_CIDPRI'].isna()
    for col in QUANTIDADES:
        flags[col+'_negativa'] = df[col].lt(0).fillna(False)
        flags[col+'_falha_conversao'] = bruto[col].notna() & df[col].isna()
    for col in VALORES:
        flags[col+'_negativo'] = df[col+'_CENTAVOS'].lt(0).fillna(False)
        flags[col+'_falha_conversao'] = bruto[col].notna() & df[col+'_CENTAVOS'].isna()
    qualidade = flags.sum().rename('registros').rename_axis('verificacao').reset_index()
    return df, qualidade


def explorar(bruto, preparado):
    ausentes = pd.DataFrame({'coluna': bruto.columns,
        'nulos_originais': bruto.isna().sum().to_numpy(),
        'nulos_apos_normalizacao': preparado[bruto.columns].isna().sum().to_numpy()})
    ausentes['percentual_apos_normalizacao'] = ausentes['nulos_apos_normalizacao'] / max(len(bruto),1) * 100
    tipos = pd.DataFrame({'coluna': bruto.columns, 'tipo_original': bruto.dtypes.astype(str).to_numpy(),
        'tipo_preparado': preparado[bruto.columns].dtypes.astype(str).to_numpy()})
    numericas = QUANTIDADES + [col+'_CENTAVOS' for col in VALORES] + ['idade_anos']
    estatisticas = preparado[numericas].describe().T
    estatisticas['mediana'] = preparado[numericas].median()
    frequencias = preparado.groupby(['sexo_descricao','faixa_etaria'],dropna=False).size().rename('registros').reset_index()
    mensal = preparado.groupby('competencia',dropna=False)[QUANTIDADES + [col+'_CENTAVOS' for col in VALORES]].sum(min_count=1).reset_index()
    mensal['diferenca_valor_centavos'] = mensal['PA_VALPRO_CENTAVOS'] - mensal['PA_VALAPR_CENTAVOS']
    ranking = preparado.groupby('PA_CODUNI',dropna=False)[['PA_QTDAPR','PA_VALAPR_CENTAVOS']].sum(min_count=1).sort_values('PA_QTDAPR',ascending=False).reset_index()
    origens = preparado.groupby('PA_MUNPCN',dropna=False)['PA_QTDAPR'].sum(min_count=1).sort_values(ascending=False).reset_index()
    procedimentos = preparado.groupby('PA_PROC_ID',dropna=False)['PA_QTDAPR'].sum(min_count=1).sort_values(ascending=False).reset_index()
    return {'tipos':tipos, 'ausentes':ausentes, 'estatisticas':estatisticas.reset_index(names='variavel'),
        'frequencias':frequencias,'producao_mensal':mensal,'estabelecimentos':ranking,
        'origens':origens,'procedimentos':procedimentos}


def executar(destino=ROOT/'resultados'):
    bruto, dimensoes = carregar_mysql()
    if bruto.empty: raise RuntimeError('O recorte de Ijuí está vazio; confira o banco.')
    preparado, qualidade = preparar(bruto)
    tabelas = explorar(bruto, preparado)
    tabelas.update({'dimensoes_banco':dimensoes,'qualidade':qualidade})
    destino = Path(destino); destino.mkdir(parents=True,exist_ok=True)
    for name, frame in tabelas.items():
        frame.to_csv(destino/(name+'.csv'),index=False)
    # Mantém todas as linhas. Limpeza conservadora; não grava nada no MySQL.
    base_dir = Path(os.environ.get('DATA_DIR', str(ROOT.parent.parent/'base'))) / 'derivados'
    base_dir.mkdir(parents=True, exist_ok=True)
    preparado.to_csv(base_dir/'ijui_preparado.csv',index=False)
    resumo = {'fonte':'MySQL / siasus.pars','filtro':"PA_UFMUN='431020'",'registros':len(bruto),
        'colunas_originais':len(bruto.columns),'colunas_preparadas':len(preparado.columns),
        'duplicatas_excedentes':int(bruto.duplicated().sum()),
        'linhas_em_grupos_duplicados':int(bruto.duplicated(keep=False).sum()),
        'linhas_excluidas':0,'politica_duplicatas':'Sinalizadas e preservadas; não há chave de atendimento que permita exclusão segura.',
        'periodo':'Arquivo de movimento agosto/2026; competências anteriores são parciais.',
        'cid':'Ausências diagnosticadas. Validade clínica/código CID não verificada: CID_COM.CNV contém apenas cinco códigos, não um catálogo completo.'}
    (destino/'resumo.json').write_text(json.dumps(resumo,ensure_ascii=False,indent=2))
    print(json.dumps(resumo,ensure_ascii=False,indent=2))
    for name in ['dimensoes_banco','qualidade','producao_mensal']:
        print('\n'+name); print(tabelas[name].to_string(index=False))
    print('\nEntrega 2 executada com sucesso. Resultados em',destino)
    return bruto, preparado, tabelas, resumo


if __name__ == '__main__':
    executar()
