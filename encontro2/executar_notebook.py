"""Executa as células Python em ordem, salva saídas no notebook e gera HTML."""
import contextlib
import html
import io
import json
import os
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent
os.chdir(ROOT)
path = ROOT/'segunda_entrega.ipynb'
notebook = json.loads(path.read_text())
namespace = {}
def markdown_simple(source):
    lines = []
    for line in source.splitlines():
        escaped = html.escape(line)
        escaped = re.sub(r'\*\*(.+?)\*\*', r'<strong>\1</strong>', escaped)
        if line.startswith('# '): lines.append('<h1>'+escaped[2:]+'</h1>')
        elif line.startswith('## '): lines.append('<h2>'+escaped[3:]+'</h2>')
        elif line.startswith('- '): lines.append('<p>• '+escaped[2:]+'</p>')
        elif line: lines.append('<p>'+escaped+'</p>')
    return ''.join(lines)

sections = []
count = 0
for cell in notebook['cells']:
    source = ''.join(cell['source'])
    if cell['cell_type'] == 'markdown':
        sections.append('<div class="texto">'+markdown_simple(source)+'</div>')
        continue
    count += 1
    outputs = []
    def display(value):
        rendered = value.to_html(index=False, border=0) if hasattr(value,'to_html') else '<pre>'+html.escape(str(value))+'</pre>'
        outputs.append({'output_type':'display_data','metadata':{},'data':{'text/html':rendered,'text/plain':str(value)}})
    namespace['display'] = display
    captured = io.StringIO()
    with contextlib.redirect_stdout(captured):
        exec(compile(source,str(path),'exec'),namespace)
    if captured.getvalue(): outputs.append({'output_type':'stream','name':'stdout','text':captured.getvalue()})
    cell['execution_count'] = count; cell['outputs'] = outputs
    sections.append('<details><summary>Ver código Python — célula '+str(count)+'</summary><pre>'+html.escape(source)+'</pre></details>')
    for item in outputs:
        if item['output_type']=='display_data': sections.append('<div class="tabela">'+item['data']['text/html']+'</div>')
        else: sections.append('<pre>'+html.escape(item['text'])+'</pre>')
    print(f'Célula {count} executada.',flush=True)
path.write_text(json.dumps(notebook,ensure_ascii=False,indent=2))
style='body{max-width:1120px;margin:40px auto;padding:0 24px;font:16px/1.6 system-ui;color:#172b3a;background:#fafbfc}.texto{margin:32px 0 18px;font-size:17px}.tabela{overflow:auto;margin:16px 0}table{border-collapse:collapse;font-size:13px;background:white}th,td{padding:7px 12px;border-bottom:1px solid #dbe2e8;text-align:left}th{background:#e7eff7}pre{white-space:pre-wrap;overflow-wrap:anywhere;background:#eef2f5;padding:16px;font-size:13px}details{margin:16px 0}summary{cursor:pointer;color:#174b80}@media print{details{display:none}body{margin:10px}.tabela{overflow:visible}}'
(ROOT/'apresentacao.html').write_text('<!doctype html><html lang="pt-BR"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Segunda entrega — SIASUS / Ijuí</title><style>'+style+'</style><body>'+''.join(sections)+'</body></html>')
print('Notebook com saídas e apresentação HTML salvos.')
