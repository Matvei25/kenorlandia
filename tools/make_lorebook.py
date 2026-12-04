"""Собирает лорбук SillyTavern из канона Кенорландии (~/kenorlandia/ru/Кенорландия/*.md).

Запуск:  python3 ~/kenorlandia/tools/make_lorebook.py
Выход:   ~/Apps/ai-linux/SillyTavern/data/default-user/worlds/kenorlandia.json
"""
import json
import re
import unicodedata
from pathlib import Path

SRC = Path.home() / 'kenorlandia/ru/Кенорландия'
OUT = Path.home() / 'Apps/ai-linux/SillyTavern/data/default-user/worlds/kenorlandia.json'
OUT.parent.mkdir(parents=True, exist_ok=True)

# ключевые термины, которые живут внутри текста, а не в заголовках:
# для каждого ищем запись, где он встречается чаще всего, и вешаем на неё ключ
ANCHORS = [
    'Эсто', 'Псебай', 'Кенорлиг', 'Универлаб', 'УВСП', 'ВСП', 'Турадура',
    'Сосисочный бензин', 'ЙБР', 'Пэмиляндия', 'Moreflexium', 'Джубга',
    'Адлер', 'Сочи', 'Кенорский язык', 'Аредский язык', 'желейки',
    'колбаситы', 'линуксоиды', 'окуляры', 'Смотрители', 'Йотасилы',
    'пневматика',
]

MAX_ENTRY = 3500          # длиннее — режем по ###
SERVICE_WORDS = ('флаг', 'герб', 'гимн', 'структура', 'вооружение', 'партии',
                 'номера телефонов', 'подразделения', 'идеологии', 'особенность',
                 'патрии', 'дополнительные заметки', 'экспериментальные вещества',
                 'влияние', 'внешность', 'интранет')
EMOJI = re.compile('[\U0001F000-\U0001FAFF\u2600-\u27BF\uFE0F\u200d]+')


def clean_title(t):
    t = EMOJI.sub('', t).strip()
    t = t.replace('**', '').strip()
    return t


def explode(t):
    """«Имя (Пояснение)» -> [Имя, Имя (Пояснение), Пояснение]."""
    t = clean_title(t)
    out = [t]
    m = re.match(r'^(.*?)\s*[（(](.+?)[)）]\s*$', t)
    if m:
        main, extra = m.group(1).strip(), m.group(2).strip()
        out.insert(0, main)
        if len(extra) > 2 and not extra.lower().startswith('не'):
            out.append(extra)
    return out


def keys_for(title, parent=''):
    keys = []
    for part in (title, parent):
        if not part:
            continue
        t = clean_title(part)
        # «Родитель — Имя» -> каждую часть отдельно
        for chunk in t.split(' — '):
            keys.extend(explode(chunk))
        keys.extend(explode(t))
    bad = {'Главные персонажи', 'Другие персонажи', 'Мемы', 'Известности',
           'Прочее', 'Особенности', 'Features', 'Структура', 'Персонажи',
           'Языки', 'Существа', 'Страны', 'Тренды', 'Source-персонажи'}
    keys = [k for k in keys if k and k not in bad
            and not any(w in k.lower() for w in SERVICE_WORDS)]
    keys = [k for k in keys if len(k) > 2]
    seen, out = set(), []
    for k in keys:
        if k.lower() not in seen:
            seen.add(k.lower())
            out.append(k)
    return out


def parse_md(path):
    """-> список (title, parent, body) по секциям ##, с разрезанием больших по ###."""
    text = path.read_text(encoding='utf-8', errors='replace')
    lines = text.splitlines()
    doc_title = clean_title(lines[0].lstrip('# ').strip()) if lines and lines[0].startswith('# ') else path.stem

    sections = []      # (title, parent, body)
    cur_h2 = None
    cur_body = []
    for line in lines[1:]:
        if line.startswith('## '):
            if cur_h2:
                sections.append((cur_h2, doc_title, '\n'.join(cur_body).strip()))
            cur_h2 = clean_title(line[3:].strip())
            cur_body = []
        elif line.startswith('# ') and not line.startswith('## '):
            if cur_h2:
                sections.append((cur_h2, doc_title, '\n'.join(cur_body).strip()))
            cur_h2 = None
            cur_body = []
        else:
            if cur_h2:
                cur_body.append(line)
    if cur_h2:
        sections.append((cur_h2, doc_title, '\n'.join(cur_body).strip()))

    # пустые секции отбрасываем
    sections = [s for s in sections if s[2].strip()]

    result = []
    for title, parent, body in sections:
        if len(body) <= MAX_ENTRY or '### ' not in body:
            result.append((title, parent, body))
            continue
        # режем по ###
        chunks, sub, buf = [], None, []
        for line in body.splitlines():
            if line.startswith('### '):
                if sub:
                    chunks.append((sub, '\n'.join(buf).strip()))
                sub = clean_title(line[4:].strip())
                buf = []
            else:
                buf.append(line)
        if sub:
            chunks.append((sub, '\n'.join(buf).strip()))
        head = '\n'.join(buf).strip() if not chunks else ''
        for name, chunk in chunks:
            if not chunk:
                continue
            # служебные подразделы приклеиваем к предыдущему
            if result and any(w in name.lower() for w in SERVICE_WORDS) and chunks:
                prev_title, prev_parent, prev_body = result[-1]
                if prev_title and clean_title(title) in prev_title:
                    result[-1] = (prev_title, prev_parent, prev_body + '\n\n### ' + name + '\n' + chunk)
                    continue
            result.append((f'{title} — {name}' if not any(w in name.lower() for w in SERVICE_WORDS) else title,
                           parent, chunk))
        if head:
            result.insert(0, (title, parent, head))
    return result


def entry(uid, title, content, keys, constant=False, order=100):
    return {
        'uid': uid,
        'key': keys or [title],
        'keysecondary': [],
        'comment': title,
        'content': content,
        'constant': constant,
        'vectorized': False,
        'selective': True,
        'selectiveLogic': 0,
        'addMemo': True,
        'order': order,
        'position': 0,
        'disable': False,
        'excludeRecursion': False,
        'preventRecursion': False,
        'delayUntilRecursion': False,
        'probability': 100,
        'useProbability': True,
        'depth': 4,
        'group': '',
        'groupOverride': False,
        'groupWeight': 100,
        'scanDepth': None,
        'caseSensitive': None,
        'matchWholeWords': None,
        'useGroupScoring': None,
        'automationId': '',
        'role': 0,
        'sticky': 0,
        'cooldown': 0,
        'delay': 0,
        'displayIndex': uid,
        'matchPersonaDescription': False,
        'matchCharacterDescription': False,
        'matchCharacterPersonality': False,
        'matchCharacterDepthPrompt': False,
        'matchScenario': False,
        'matchCreatorNotes': False,
        'triggers': [],
        'ignoreBudget': False,
    }


def main():
    entries = {}
    uid = 0

    # 1. Обзор мира — всегда в контексте
    overview = (
        'Кенорландия (Kenorlandia) — вымышленная вселенная, время действия — 2026 год.\n'
        'Государства вымышленные и находятся на Кавказе / в Закавказье (если не сказано иное).\n'
        'Ключевые силы: Либеральная Кенорская Республика (ЛКР, столица Кенорлиг), '
        'технократический Йотагос и его Универлаб, Альянс (The Combine) — тоталитарная структура, '
        'Пэмиляндия (монархия вокруг Пэм и компании Moreflexium), Бобия, Ареда, Турадура.\n'
        'Население: люди, желейки (дружелюбные желе-существа), колбаситы (полуразумные и агрессивные), '
        'линуксоиды, вортигонты, муравьиные львы, хедкрабы, монкехи, дурачёчки.\n'
        'Валюта Кенорландии — кенорский еллейдж (ELJ). Языки: кенорский, аредский, английский.\n'
        'Тон мира: серьёзная внутренняя логика даже в комичных сценах; сатира на политику, '
        'технократию и интернет-мемы допустима, но без перебора.'
    )
    entries[str(uid)] = entry(uid, 'Обзор мира', overview,
                              ['Кенорландия', 'Kenorlandia', 'ЛКР', 'Удивительная вселенная'],
                              constant=True, order=1)
    uid += 1

    # 2. Правила стиля — всегда в контексте
    rules = (
        'Правила для сценариста (лор Кенорландии):\n'
        '- Пиши как часть мира. Никогда не ссылайся на «файлы», «документы», «в лоре сказано».\n'
        '- Никогда не отказывайся из-за нехватки данных: придумывай логично, не ломая лор.\n'
        '- Не добавляй мелкие технические детали (вольтаж, батарейки, домены, телефонные коды), если они не двигают сюжет.\n'
        '- Не упоминай окуляры пехоты Альянса без нужды.\n'
        '- Йотагос — микрогосударство, не вставляй его в сцены, где он не нужен.\n'
        '- Не добавляй персонажей в сцены, где их быть не должно.\n'
        '- Мемы и тренды — умеренно.\n'
        '- ВСП (Великие Сосисочные Племена) ≠ УВСП (Урбанские, районы внутри городов).\n'
        '- Альянс, Турадура и ВСП независимы друг от друга.\n'
        '- Речь персонажей: Матвей матерится, Тукс говорит сленгом, Пэм наивна.\n'
        '- Желейки дружелюбны, колбаситы полуразумны и агрессивны.'
    )
    entries[str(uid)] = entry(uid, 'Правила стиля', rules,
                              ['правила', 'стиль', 'как писать'], constant=True, order=2)
    uid += 1

    stats = []
    for path in sorted(SRC.glob('*.md')):
        if path.name in ('замечания.md', 'заметки.md', 'README.md'):
            continue
        secs = parse_md(path)
        for title, parent, body in secs:
            body = body.strip()
            if len(body) < 40:
                continue
            keys = keys_for(title, parent)
            if not keys:
                keys = [clean_title(title)]
            entries[str(uid)] = entry(uid, f'{parent}: {title}' if parent else title, body, keys,
                                      order=100 + uid)
            uid += 1
        stats.append((path.name, len(secs)))

    # якоря: термины из текста -> ключ на самую подходящую запись
    for term in ANCHORS:
        best, best_score = None, 0
        for v in entries.values():
            n = v['content'].lower().count(term.lower())
            if not n:
                continue
            # приоритет: термин в комментарии, потом частота, потом более короткая запись
            score = n * 10 + (100 if term.lower() in v['comment'].lower() else 0)
            if best is None or score > best_score or (score == best_score and len(v['content']) < len(best['content'])):
                best, best_score = v, score
        if best is not None:
            if term.lower() not in {k.lower() for k in best['key']}:
                best['key'].append(term)

    # ручные привязки: термин -> подстрока комментария записи-хозяина
    FIXED = {'Псебай': 'Города и мелкие поселения',
             'Эсто': 'Города и мелкие поселения'}
    for term, host in FIXED.items():
        target = next((v for v in entries.values() if host in v['comment']), None)
        if target is None:
            continue
        for v in entries.values():
            v['key'] = [k for k in v['key'] if k.lower() != term.lower()]
        target['key'].append(term)

    # SillyTavern ждёт {"entries": {...}}; оставляем только поля, которые есть
    # в проверенном рабочем лорбуке (лишние из новых версий ST не нужны)
    allowed = {'uid', 'key', 'keysecondary', 'comment', 'content', 'constant', 'vectorized',
               'selective', 'addMemo', 'order', 'position', 'disable', 'excludeRecursion',
               'preventRecursion', 'delayUntilRecursion', 'probability', 'useProbability',
               'depth', 'group', 'groupOverride', 'groupWeight', 'scanDepth',
               'caseSensitive', 'matchWholeWords', 'useGroupScoring', 'automationId',
               'role', 'sticky', 'cooldown', 'delay', 'displayIndex'}
    entries = {k: {kk: vv for kk, vv in v.items() if kk in allowed} for k, v in entries.items()}
    payload = {'entries': entries}
    OUT.write_text(json.dumps(payload, ensure_ascii=False, indent=1), encoding='utf-8')

    total = sum(len(e['content']) for e in entries.values())
    print(f'файл: {OUT}')
    print(f'записей: {len(entries)}, символов лора: {total}')
    for name, n in stats:
        print(f'  {name}: {n} секций')
    print('--- примеры:')
    for k in list(entries)[3:8]:
        e = entries[k]
        print(f"  [{k}] {e['comment']} | ключи: {e['key'][:4]} | {len(e['content'])} симв.")


if __name__ == '__main__':
    main()
