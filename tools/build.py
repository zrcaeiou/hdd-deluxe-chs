# -*- coding: utf-8 -*-
r"""Build Chinese text files + repacked data.dta for H&D Deluxe (no exe modification).

Strategy (no exe modification): the game is switched to language=Japan (index 5)
via the virtualized registry value HKLM\...\Hidden and Dangerous Deluxe\1.50\language,
because the engine's wide-text helpers (MakeGameText/AddGameText/TheEnd/...) only
behave correctly when language==5.  The Chinese text therefore replaces the
text\japan* members, using the English files as the ID/text template.
  text\japan\common.txt, gold.txt            UI/common texts (offset 0)
  text\japan.0\gamemenu.txt, missions.txt    original campaign texts (offset 0)
  text\japan.1\gamemenu.txt, missions.txt    Deluxe campaign texts (offset 1000000)
credits.txt stays original English.

Usage:
  python -I -X utf8 tools/build.py            # build out/data.dta
  python -I -X utf8 tools/build.py --check    # only report translation coverage
"""
import glob
import hashlib
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import rar4  # noqa: E402

ORIG = os.path.join(ROOT, '_orig', 'data.dta.orig')
OUT = os.path.join(ROOT, 'out', 'data.dta')
ZH = os.path.join(ROOT, 'src', 'zh')

# (target archive member, source archive member (English template), translation stem)
FILES = [
    (r'text\japan\common.txt',     r'text\english\common.txt',     'common'),
    (r'text\japan\gold.txt',       r'text\english\gold.txt',       'gold'),
    (r'text\japan.0\gamemenu.txt', r'text\english.0\gamemenu.txt', 'gamemenu_0'),
    (r'text\japan.0\missions.txt', r'text\english.0\missions.txt', 'missions_0'),
    (r'text\japan.1\gamemenu.txt', r'text\english.1\gamemenu.txt', 'gamemenu_1'),
    (r'text\japan.1\missions.txt', r'text\english.1\missions.txt', 'missions_1'),
]

ENTRY_RE = re.compile(r'^\s*(\d+)\s+"(.*)"\s*(?:;.*|//.*)?$')


def parse_text(raw):
    if raw[:2] == b'\xff\xfe':
        s = raw.decode('utf-16-le')
    else:
        s = raw.decode('cp1252', errors='replace')
    out = []
    for line in s.splitlines():
        m = ENTRY_RE.match(line)
        if m:
            out.append((int(m.group(1)), m.group(2)))
    return out


def load_zh(stem):
    d = {}
    for p in sorted(glob.glob(os.path.join(ZH, stem + '*.json'))):
        with open(p, 'r', encoding='utf-8') as f:
            part = json.load(f)
        for k, v in part.items():
            d[int(k)] = v
    return d


def validate_text(s, where):
    if '"' in s:
        raise ValueError('ASCII double quote in text (%s): %r' % (where, s[:60]))
    if '\r' in s or '\n' in s or '\t' in s:
        raise ValueError('control char in text (%s): %r' % (where, s[:60]))
    if '//' in s:
        raise ValueError('// in text (%s): %r' % (where, s[:60]))
    if len(s) > 1500:
        raise ValueError('text too long (%d) (%s)' % (len(s), where))


def encode_text_file(entries):
    lines = ['%d "%s"' % (i, t) for i, t in entries]
    # NOTE: AddLinesW always skips the first line (BOM rides on it), so emit a
    # leading empty line after the BOM like the original japan files do.
    body = '\r\n' + '\r\n'.join(lines) + '\r\n'
    return b'\xff\xfe' + body.encode('utf-16-le')


def main():
    check_only = '--check' in sys.argv
    raw = open(ORIG, 'rb').read()
    arch = rar4.Rar4Archive.parse(raw)
    by_name = {e.name.decode('latin1'): e for e in arch.entries}

    zh = {stem: load_zh(stem) for _, _, stem in FILES}

    # coverage report
    print('%-34s %6s %6s  %s' % ('file', 'ids', 'todo', 'missing sample'))
    total_missing = 0
    for name, src, stem in FILES:
        orig = parse_text(by_name[src].data)
        z = zh[stem]
        uniq = sorted(set(i for i, _ in orig))
        missing = [i for i in uniq if i not in z]
        extra = sorted(set(z) - set(uniq))
        total_missing += len(missing)
        print('%-34s %6d %6d  %s%s' % (
            name, len(uniq), len(missing),
            ','.join(map(str, missing[:16])),
            ('  EXTRA:' + ','.join(map(str, extra[:10]))) if extra else ''))
    print('total missing:', total_missing)
    if check_only:
        return

    replacements = {}
    for name, src, stem in FILES:
        orig = parse_text(by_name[src].data)
        z = zh[stem]
        entries = []
        for i, t in orig:
            nt = z.get(i, t)
            if i in z:
                validate_text(nt, '%s#%d' % (name, i))
            entries.append((i, nt))
        data = encode_text_file(entries)
        replacements[name.encode('latin1')] = data
        print('build %-34s entries=%4d bytes=%6d' % (name, len(entries), len(data)))

    new_raw = arch.build(replacements)
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, 'wb') as f:
        f.write(new_raw)
    print('wrote %s (%d bytes, orig %d, md5 %s)' % (
        OUT, len(new_raw), len(raw), hashlib.md5(new_raw).hexdigest()))

    # verify round trip
    a2 = rar4.Rar4Archive.parse(new_raw)
    m2 = {e.name.decode('latin1'): e for e in a2.entries}
    assert len(a2.entries) == len(arch.entries)
    for name, src, stem in FILES:
        raw2 = m2[name].data
        assert raw2[:2] == b'\xff\xfe'
        d = dict(parse_text(raw2))
        for k, v in zh[stem].items():
            if k in d:
                assert d[k] == v, (name, k, d[k][:40], v[:40])
    # untouched members must be byte-identical
    for e in arch.entries:
        if e.name.decode('latin1') not in [n for n, _, _ in FILES]:
            e2 = m2[e.name.decode('latin1')]
            assert e2.data == e.data, e.name
    print('round-trip verify OK')


if __name__ == '__main__':
    main()
