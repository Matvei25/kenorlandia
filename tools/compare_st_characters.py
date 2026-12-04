"""Сравнение карточек персонажей SillyTavern с каноном Кенорландии."""
import base64
import json
import re
from pathlib import Path

CHARS = Path.home() / 'Apps/ai-linux/SillyTavern/data/default-user/characters'
CANON = Path.home() / 'kenorlandia/ru/Кенорландия/персонажи.md'


def png_text_chunks(path):
    data = path.read_bytes()
    if data[:8] != b'\x89PNG\r\n\x1a\n':
        return {}
    pos, out = 8, {}
    while pos + 8 <= len(data):
        length = int.from_bytes(data[pos:pos + 4], 'big')
        ctype = data[pos + 4:pos + 8]
        chunk = data[pos + 8:pos + 8 + length]
        if ctype == b'tEXt':
            key, _, val = chunk.partition(b'\x00')
            try:
                out[key.decode('latin-1')] = val.decode('utf-8')
            except UnicodeDecodeError:
                pass
        elif ctype == b'zTXt':
            key, _, rest = chunk.partition(b'\x00')
            try:
                import zlib
                out[key.decode('latin-1')] = zlib.decompress(rest[1:]).decode('utf-8')
            except Exception:
                pass
        pos += 12 + length
    return out


def card_info(path):
    chunks = png_text_chunks(path)
    raw = chunks.get('chara') or chunks.get('ccv3')
    if not raw:
        return None
    try:
        obj = json.loads(base64.b64decode(raw).decode('utf-8'))
    except Exception:
        return None
    if 'data' in obj and isinstance(obj['data'], dict):
        obj = obj['data']
    return obj


def canon():
    text = CANON.read_text(encoding='utf-8')
    out = {}
    cur = None
    for line in text.splitlines():
        if line.startswith('### '):
            cur = line[4:].strip()
            out[cur] = {}
        elif line.startswith('- **') and cur:
            m = re.match(r'- \*\*(.+?)\*\*: ?(.*)', line)
            if m:
                out[cur][m.group(1).strip()] = m.group(2).strip()
    return out


def norm(s):
    s = s.lower().replace('ё', 'е')
    return re.sub(r'[^a-zа-я0-9]', '', s)


def main():
    c = canon()
    cards = {}
    for p in sorted(CHARS.glob('*.png')):
        info = card_info(p)
        name = (info or {}).get('name') or p.stem
        cards[name] = (p.name, info or {})

    print(f'карточек в ST: {len(cards)} | персонажей в каноне: {len(c)}')
    cn = {norm(k.split(' (')[0]): k for k in c}

    matched_canon = set()
    extra = []
    # 1) точные совпадения
    hits = {}
    for name in cards:
        hits[name] = cn.get(norm(name))
        if hits[name]:
            matched_canon.add(hits[name])
    # 2) мягкие — только для несовпавших
    for name in cards:
        if hits[name]:
            continue
        key = norm(name)
        hit = None
        if hit is None:
            # мягкое совпадение: вложенность
            for ck, orig in cn.items():
                if len(ck) > 3 and (ck in key or key in ck):
                    hit = orig
                    break
        hits[name] = hit
    for name, (fn, info) in cards.items():
        hit = hits[name]
        if hit:
            matched_canon.add(hit)
            # сравнение возраста
            ca = c[hit].get('Возраст', '')
            desc = (info.get('description') or '') + ' ' + (info.get('personality') or '')
            m = re.search(r'(\d{1,2})\s*(?:лет|года|год|years?)', desc)
            ca_num = re.search(r'(\d{1,2})', ca)
            if m and ca_num and m.group(1) != ca_num.group(1):
                print(f'РАСХОЖДЕНИЕ ВОЗРАСТА: {hit} — канон {ca_num.group(1)}, карточка {m.group(1)} ({fn})')
        else:
            extra.append((name, fn, len(info.get('description') or '')))

    print('\n--- в каноне, но НЕТ карточки:')
    missing = [k for k in c if k not in matched_canon]
    for k in missing:
        print('  -', k, '|', c[k].get('Возраст', ''), '|', c[k].get('Фамилия', ''))
    if not missing:
        print('  (все есть)')

    print('\n--- карточки вне канона персонажей:')
    for name, fn, dl in extra:
        print(f'  - {name} ({fn}, описание {dl} симв.)')


if __name__ == '__main__':
    main()
