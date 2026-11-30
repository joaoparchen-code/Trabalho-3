"""Leitura sequencial dos tipos DBF presentes nas fontes fornecidas."""
import struct
from pathlib import Path

def header(path):
    with open(path, 'rb') as f:
        h = f.read(32)
        count, offset, size = struct.unpack_from('<IHH', h, 4)
        fields = []
        while f.tell() < offset:
            first = f.read(1)
            if first == b'\r': break
            d = first + f.read(31)
            fields.append((d[:11].split(b'\0')[0].decode('ascii'), chr(d[11]), d[16], d[17]))
    assert sum(x[2] for x in fields) + 1 == size, path
    return count, offset, size, fields

def sqltype(field):
    name, kind, width, decimals = field
    if kind == 'C': return f'VARCHAR({width})'
    if kind in ('N','F'): return f'DECIMAL({min(65, max(width, decimals+1))},{decimals})'
    if kind == 'D': return 'DATE'
    if kind == 'L': return 'CHAR(1)'
    raise ValueError(f'Tipo não suportado: {field}')

def rows(path):
    count, offset, size, fields = header(path)
    with open(path,'rb') as f:
        f.seek(offset)
        for i in range(count):
            row = f.read(size)
            if len(row) != size: raise ValueError(f'DBF truncado: {path}, registro {i}')
            if row[:1] == b'*': continue
            if row[:1] != b' ': raise ValueError(f'Marcador DBF inválido: {path}, registro {i}')
            pos = 1; values = []
            for name, kind, width, decimals in fields:
                value = row[pos:pos+width].decode('latin1').strip(); pos += width
                if not value: value = None
                elif kind == 'D': value = f'{value[:4]}-{value[4:6]}-{value[6:8]}'
                values.append(value)
            yield values

def to_csv(source, target):
    """CSV UTF-8, vírgula, aspas duplas duplicadas e cabeçalho."""
    import csv
    count = 0
    target = Path(target)
    temporary = target.with_suffix(target.suffix + '.tmp')
    with temporary.open('w', encoding='utf-8', newline='') as f:
        writer = csv.writer(f, delimiter=',', quotechar='"', doublequote=True,
                            lineterminator=chr(10))
        writer.writerow([field[0] for field in header(source)[3]])
        for values in rows(source):
            writer.writerow(values)
            count += 1
            if count % 500000 == 0:
                print(f'{Path(source).name}: {count:,} registros convertidos para CSV', flush=True)
    temporary.replace(target)
    return count

def csv_load_sql(table, fields):
    """Variáveis de sessão preservam campos vazios como NULL, inclusive números."""
    variables = [f'@csv_{i}' for i in range(len(fields))]
    assignments = [f"{field[0]}=NULLIF({var}, '')" for field, var in zip(fields, variables)]
    return (f"LOAD DATA LOCAL INFILE %s INTO TABLE {table} "
            "CHARACTER SET utf8mb4 FIELDS TERMINATED BY ',' "
            "OPTIONALLY ENCLOSED BY '\"' ESCAPED BY '' "
            "LINES TERMINATED BY '" + chr(92) + "n' IGNORE 1 LINES (" +
            ', '.join(variables) + ') SET ' + ', '.join(assignments))
