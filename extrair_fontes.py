"""Valida os ZIPs fornecidos em aula e extrai apenas os DBFs/DBC necessários."""
from pathlib import Path
import hashlib,json,zipfile,shutil
ROOT=Path(__file__).resolve().parent
DATA_ROOT=(ROOT.parent/'base').resolve()
manifest=json.loads((ROOT/'dados/fontes.json').read_text())
for item in manifest:
    path=DATA_ROOT/'arquivos'/item['arquivo']
    if not path.is_file():raise SystemExit(f'Falta {path.name}. Consulte dados/README.md.')
    with path.open('rb') as f: digest=hashlib.file_digest(f,'sha256').hexdigest()
    if digest!=item['sha256']:raise SystemExit(f'Arquivo diferente da fonte validada: {path.name}. Não foi extraído.')
# Cada destino é controlado pelo programa, sem extrair caminhos arbitrários do ZIP.
for item in manifest:
    total=0
    with zipfile.ZipFile(DATA_ROOT/'arquivos'/item['arquivo']) as archive:
        targets=set()
        for member in archive.infolist():
            name=Path(member.filename).name
            if item['arquivo']=='base-territorial.zip' and name.lower().endswith('.dbf'):
                target=DATA_ROOT/'04-base_territorial_abr26'/name.lower()
            elif item['arquivo']=='TAB_SIA.zip' and name.lower() in {'cadgerrs.dbf','tb_sigtaw.dbf','cbo.dbf'}:
                canonical={'cadgerrs.dbf':'CADGERRS.dbf','tb_sigtaw.dbf':'TB_SIGTAW.dbf','cbo.dbf':'CBO.dbf'}
                target=DATA_ROOT/'TAB_SIA/DBF'/canonical[name.lower()]
            elif name.lower()=='pars2608.dbc':
                target=DATA_ROOT/'Aula 09.11.26/PARS2608.dbc'
            else:continue
            if target in targets:raise ValueError(f'Entrada duplicada no ZIP: {name}')
            targets.add(target);target.parent.mkdir(parents=True,exist_ok=True)
            tmp=target.with_suffix('.extraindo')
            with archive.open(member) as inp,tmp.open('wb') as out:shutil.copyfileobj(inp,out)
            tmp.replace(target);total+=1
    print(f'{item["arquivo"]}: {total} arquivos extraídos.')
