"""Build the Open Models site from data/ into dist/. Standard library only, with JavaScript for catalog search:
tabs, sorting and filters are CSS radio buttons, tooltips are SVG <title> elements, the hero figure is a CSS animation.

data/us.csv, china.csv, world.csv   one row per model (see CONTRIBUTING.md)
data/*-scores.csv                   lab-reported benchmark scores (benchmarks page)
data/independent.csv                scores from independent evaluators (front-page ranking)
data/labs.csv                       lab -> company or research
data/hf.json                        Hugging Face downloads and dates (written by refresh.py)
geo/countries.json                  simplified Natural Earth outlines (public domain)
"""
import csv, html, json, math, re, shutil
from collections import Counter, defaultdict
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DIST = ROOT / 'dist'
MODEL_COLS = ['model', 'hf_id', 'lab', 'country', 'released', 'total_params_b', 'active_params_b', 'context', 'license',
              'openness', 'openness_evidence', 'notes']
LEVELS = [('weights', 'Open weights', "You can download the weights and run them. The training data or code isn't public."),
          ('development', 'Open development', 'The training code, data and recipe are public too, but the license limits how you can use or change the model.'),
          ('source', 'Open source', 'Everything is public, under a license that lets anyone use, change and share it.')]
LEVEL_NAME = {k: n for k, n, _ in LEVELS}
ARCHS = [('dense', 'Dense', '#257de0'), ('moe', 'MoE', '#f47230'), ('other', 'Other', '#00b894')]
ARCH_NAME = {k: n for k, n, _ in ARCHS}
ARCH_COLOR = {k: c for k, _, c in ARCHS}
KINDS = [('company', 'Companies'), ('research', 'Research labs')]
TASKS = [('math', 'Math'), ('coding', 'Coding'), ('knowledge', 'Knowledge'), ('agents', 'Agents')]
TIERS = [('laptop', 'Laptop', 16), ('gpu', 'One GPU', 80), ('node', 'One server', 640), ('cluster', 'Cluster', math.inf)]
YEARS = [('2026', '2026'), ('2025', '2025'), ('old', 'Earlier')]
SORTS = [('new', 'Newest'), ('used', 'Popular'), ('updated', 'Recently updated'), ('small', 'Smallest'), ('large', 'Largest')]
BLUE = ['#cce3fd', '#9dc8f7', '#6aabf1', '#338ced', '#2370cd', '#1757ac', '#0e3d7e']
ALIASES = {'United States': 'United States of America', 'Czech Republic': 'Czechia'}
MOE_HINT = r'\bmoe\b|mixture[- ]of[- ]experts|experts?\b|activated|active params|active not stated|active count|-A\d+(\.\d+)?B\b|\bA\d+(\.\d+)?B\b'
e = lambda s: html.escape(str(s), quote=True)


def fail(msg):
    raise SystemExit('build failed: ' + msg)


def num(s, field, where, allow_empty=False):
    s = (s or '').strip().replace(',', '')
    if not s:
        if allow_empty:
            return None
        fail('%s missing in %s' % (field, where))
    try:
        return float(s)
    except ValueError:
        fail('%s=%r is not a number in %s' % (field, s, where))


def canon(name):
    """Group the ways labs print the same benchmark. Tools and no tools, and different versions, stay apart."""
    n = name.strip()
    l = n.lower().replace('’', "'")
    tools = ' (with tools)' if re.search(r'w/ ?tools|with tools|with search', l) else ''
    if 'aime' in l:
        yr = '2026' if re.search(r"(20)?'?26", l) else '2025' if re.search(r"(20)?'?25", l) else ''
        return ('AIME %s' % yr).strip() + tools
    if 'hmmt' in l:
        return 'HMMT Feb %s' % ('2026' if '26' in l else '2025') + tools
    if re.search(r'math.?500', l):
        return 'MATH-500'
    if 'livecodebench' in l or re.match(r'lcb\b', l):
        v = re.search(r'v(\d)', l)
        return 'LiveCodeBench v%s' % v.group(1) if v else 'LiveCodeBench'
    if re.search(r'swe.?bench.*verified', l):
        return 'SWE-bench Verified'
    if 'aider' in l:
        return 'Aider Polyglot'
    if 'gpqa' in l:
        return ('GPQA Diamond' if 'diamond' in l else 'GPQA') + tools
    if re.search(r'\bhle\b|humanity', l):
        return ('HLE-Diamond' if 'diamond' in l else "Humanity's Last Exam") + (tools or ' (no tools)')
    if re.search(r'mmlu.?pro', l):
        return 'MMLU-Pro'
    if re.search(r'terminal.?bench', l):
        v = re.search(r'(\d\.\d)', l)
        return 'Terminal-Bench %s' % v.group(1) if v else 'Terminal-Bench'
    if re.search(r'tau ?2|τ²|tau²', l):
        d = next((x for x in ('airline', 'retail', 'telecom') if x in l), None)
        return 'τ²-bench ' + (d.capitalize() if d else 'average')
    if re.search(r'tau.?bench', l):
        d = next((x for x in ('airline', 'retail') if x in l), None)
        return ('τ-bench ' + (d.capitalize() if d else '')).strip()
    if 'browsecomp' in l:
        return 'BrowseComp'
    return n


def read(name):
    p = ROOT / 'data' / name
    return list(csv.DictReader(p.open(encoding='utf-8'))) if p.exists() else []


def load():
    kinds = {r['lab']: r['kind'] for r in read('labs.csv')}
    arch_over = {r['model']: r['arch'] for r in read('arch.csv')}
    scores, indep = defaultdict(list), defaultdict(list)
    for f in sorted((ROOT / 'data').glob('*-scores.csv')):
        for i, r in enumerate(read(f.name), 2):
            where = '%s:%d' % (f.name, i)
            if r.get('task') not in dict(TASKS):
                fail('task %r in %s' % (r.get('task'), where))
            if not (r.get('source_url') or '').startswith('http'):
                fail('source_url missing in ' + where)
            scores[r['hf_id'].strip()].append(dict(task=r['task'], bench=canon(r['benchmark']), printed=r['benchmark'].strip(),
                                                   score=num(r['score'].rstrip('%'), 'score', where),
                                                   setting=(r.get('setting') or '').strip(), src=r['source_url'].strip()))
    for i, r in enumerate(read('independent.csv'), 2):
        v = num(re.sub(r'[^\d.\-]', '', r.get('value') or ''), 'value', 'independent.csv:%d' % i, True)
        if v is not None and (r.get('url') or '').startswith('http'):
            indep[r['hf_id'].strip()].append(dict(source=r['source'].strip(), metric=r['metric'].strip(), value=v,
                                                  as_of=(r.get('as_of') or '').strip(), url=r['url'].strip()))
    hf = json.loads((ROOT / 'data' / 'hf.json').read_text()) if (ROOT / 'data' / 'hf.json').exists() else {}
    models, seen = [], set()
    for region in ('us', 'china', 'world'):
        for i, r in enumerate(read(region + '.csv'), 2):
            where = '%s.csv:%d' % (region, i)
            if r['openness'] not in LEVEL_NAME:
                fail('openness %r in %s' % (r['openness'], where))
            if not re.fullmatch(r'\d{4}-\d\d-\d\d', r['released'].strip()):
                fail('released %r in %s' % (r['released'], where))
            if r.get('lab') not in kinds:
                fail('lab %r missing from labs.csv (%s)' % (r.get('lab'), where))
            m = {k: (r.get(k) or '').strip() for k in MODEL_COLS}
            key = m['hf_id'] or m['model']
            if key in seen:
                fail('duplicate model ' + key)
            seen.add(key)
            m['total'] = num(r['total_params_b'], 'total_params_b', where, True)
            m['active'] = num(r['active_params_b'], 'active_params_b', where, True)
            m['ctx'] = num(r['context'], 'context', where, True)
            m['kind'] = kinds[m['lab']]
            text = (m['model'] + ' ' + m['notes']).lower()
            m['arch'] = arch_over.get(m['model']) or ('other' if 'diffusion' in text or 'llada' in text
                                                      else 'other' if re.search(r'mamba|hybrid|falcon-h1|jamba|lfm3|rwkv|state.space', text)
                                                      and not (m['active'] or re.search(MOE_HINT, text, re.I))
                                                      else 'dense' if re.search(r'\bdense\b', text)
                                                      else 'moe' if m['active'] or re.search(MOE_HINT, m['model'] + ' ' + m['notes'], re.I)
                                                      else 'dense')
            y = m['released'][:4]
            m['year'] = y if y in ('2026', '2025') else 'old'
            h = hf.get(m['hf_id'], {})
            m['downloads'] = h.get('downloads') or 0
            m['updated'] = (h.get('lastModified') or m['released'])[:10]
            m['scores'] = scores.get(m['hf_id'], [])
            m['indep'] = indep.get(m['hf_id'], [])
            m['gb'] = {b: m['total'] * f for b, f in (('bf16', 2), ('int8', 1), ('int4', .5))} if m['total'] else None
            m['tier'] = next(t for t, _, cap in TIERS if m['gb']['int4'] <= cap) if m['gb'] else 'unknown'
            models.append(m)
    return models


def fmt_params(b):
    return ('%.2gT' % (b / 1000)) if b >= 1000 else ('%.3g' % b) + 'B'


def fmt_gb(g):
    return ('%.0f GB' % g if g >= 10 else '%.1f GB' % g) if g < 1000 else '%.1f TB' % (g / 1000)


def fmt_n(n):
    return '%.1fM' % (n / 1e6) if n >= 1e6 else '%.0fk' % (n / 1e3) if n >= 1e3 else str(n)


def short(s, n):
    return s if len(s) <= n else s[:n - 1] + '…'


def slug(s):
    return re.sub(r'[^a-z0-9]+', '-', s.lower()).strip('-')


def link(m):
    return 'https://huggingface.co/' + m['hf_id'] if m['hf_id'] else 'models.html'


# ---------- figures ----------

def hero_figure(models, width=1040, height=300):
    """Every model as a dot, size against release date, appearing in release order (CSS animation, loops)."""
    ms = sorted((m for m in models if m['total']), key=lambda m: m['released'])
    d0 = date.fromisoformat(ms[0]['released']).toordinal() - 20
    d1 = date.fromisoformat(ms[-1]['released']).toordinal() + 20
    lo, hi = 0.05, max(m['total'] for m in ms) * 1.8
    L, R, T, B = 46, 28, 10, 28
    X = lambda d: L + (width - L - R) * (d - d0) / (d1 - d0)
    Y = lambda p: T + (height - T - B) * (1 - (math.log10(p) - math.log10(lo)) / (math.log10(hi) - math.log10(lo)))
    out = ['<svg class="chart hero-fig" viewBox="0 0 %d %d" role="img" aria-label="Open models by size and release date">' % (width, height)]
    for p in (0.1, 1, 10, 100, 1000):
        out.append('<line class="grid" stroke="#e5e5e5" x1="%d" x2="%d" y1="%.1f" y2="%.1f"/><text class="tick" fill="#8a8a8a" '
                   'font-size="11" x="%d" y="%.1f" text-anchor="end">%s</text>' % (L, width - R, Y(p), Y(p), L - 6, Y(p) + 4, fmt_params(p)))
    for yr in range(date.fromordinal(d0).year, date.fromordinal(d1).year + 1):
        for mo in (1, 7):
            o = date(yr, mo, 1).toordinal()
            if d0 <= o <= d1:
                out.append('<text class="tick" fill="#8a8a8a" font-size="11" x="%.1f" y="%d" text-anchor="middle">%s</text>'
                           % (X(o), height - 8, date(yr, mo, 1).strftime('%b %Y')))
    n = len(ms)
    for i, m in enumerate(ms):
        x, y = X(date.fromisoformat(m['released']).toordinal()), Y(max(m['total'], lo))
        tip = '%s · %s\n%s parameters%s · %s\n%s · released %s' % (
            m['model'], m['lab'], fmt_params(m['total']), ' (%s active)' % fmt_params(m['active']) if m['active'] else '',
            ARCH_NAME[m['arch']], LEVEL_NAME[m['openness']], m['released'])
        ring = m['openness'] != 'weights'
        out.append('<a href="%s" class="dot"><title>%s</title><circle cx="%.1f" cy="%.1f" r="%.1f" fill="%s" class="ar-%s%s" '
                   'style="animation-delay:%.2fs"/></a>' % (e(link(m)), e(tip), x, y, 6 if ring else 4.5, ARCH_COLOR[m['arch']],
                                                         m['arch'], ' ring' if ring else '', 9.0 * i / n))
    out.append('</svg>')
    return ''.join(out)


def bars(rows, value, label_w, width, fmt_tip, href, max_v=None, label_n=30, base=0):
    """Horizontal bars, one series. rows = [(score_dict, model)]."""
    rh, gap = 15, 8
    h = len(rows) * (rh + gap)
    top = max_v or max(value(s) for s, _ in rows)
    out = ['<svg class="chart" viewBox="0 0 %d %d" role="img">' % (width, h)]
    for i, (s, m) in enumerate(rows):
        y = i * (rh + gap)
        w = max(2, (width - label_w - 56) * (value(s) - base) / (top - base))
        out.append('<a href="%s" class="bar"><title>%s</title><rect class="hit" x="0" y="%d" width="%d" height="%d" fill="#fff" fill-opacity="0"/>'
                   '<text class="lab" text-anchor="end" font-size="12.5" fill="#191919" x="%d" y="%d">%s</text>'
                   '<rect x="%d" y="%d" width="%.1f" height="%d" rx="3" fill="#257de0" class="b1"/>'
                   '<text class="val" font-size="12" fill="#666" x="%.1f" y="%d">%g</text></a>'
                   % (e(href(s)), e(fmt_tip(s, m)), y - 3, width, rh + gap, label_w - 12, y + 12, e(short(m['model'], label_n)),
                      label_w, y + 1, w, rh - 2, label_w + w + 7, y + 12, value(s)))
    out.append('</svg>')
    return ''.join(out)


def ranking(models, metric, kind=None, top=20):
    rows = []
    for m in models:
        if kind and m['kind'] != kind:
            continue
        vals = [x for x in m['indep'] if x['metric'] == metric]
        if vals:
            rows.append((max(vals, key=lambda x: x['value']), m))
    rows.sort(key=lambda x: -x[0]['value'])
    rows = rows[:top]
    if not rows:
        return '<p class="sub">No independent scores yet for this group.</p>'
    lo = min(x['value'] for x, _ in rows)
    base = math.floor((lo - 0.1 * (rows[0][0]['value'] - lo) - 1) / 50) * 50 if metric == 'Text arena score' else 0
    tip = lambda x, m: '%s · %s, %s\n%s: %g (%s%s)\n%s · %s' % (m['model'], m['lab'], m['country'], metric, x['value'], x['source'],
                                                               ', ' + x['as_of'] if x['as_of'] else '', LEVEL_NAME[m['openness']], ARCH_NAME[m['arch']])
    return bars(rows, lambda x: x['value'], 240, 1040, tip, lambda x: x['url'], base=base)


def bench_chart(models, bench):
    rows = []
    for m in models:
        vals = [s for s in m['scores'] if s['bench'] == bench]
        if vals:
            rows.append((max(vals, key=lambda s: s['score']), m))
    rows.sort(key=lambda x: -x[0]['score'])
    tip = lambda s, m: '%s · %s\n%s: %g%s\nAs printed by the lab: %s' % (m['model'], m['lab'], bench, s['score'],
                                                                         ' · ' + s['setting'] if s['setting'] else '', s['printed'])
    return bars(rows[:12], lambda s: s['score'], 175, 500, tip, lambda s: s['src'], max(100.0, rows[0][0]['score']), 24)


def world_map(models, width=1040):
    geo = json.loads((ROOT / 'geo' / 'countries.json').read_text())
    by = defaultdict(list)
    for m in models:
        by[ALIASES.get(m['country'], m['country'])].append(m)
    A1, A2, A3, A4 = 1.340264, -0.081106, 0.000893, 0.003796
    k = math.sqrt(3) / 2

    def proj(lon, lat):
        lam, phi = math.radians(lon), math.radians(lat)
        t = math.asin(k * math.sin(phi))
        x = 2 * math.sqrt(3) * lam * math.cos(t) / (3 * (9 * A4 * t ** 8 + 7 * A3 * t ** 6 + 3 * A2 * t ** 2 + A1))
        return x, A4 * t ** 9 + A3 * t ** 7 + A2 * t ** 3 + A1 * t
    xmax, ymax, ymin = proj(180, 0)[0], proj(0, 84)[1], proj(0, -58)[1]
    s = (width - 20) / (2 * xmax)
    oy = 10 + ymax * s
    bins = [1, 3, 6, 11, 21, 41]

    def color(n):
        return '#efefef' if not n else BLUE[max(i for i, b in enumerate(bins) if n >= b) + 1]
    out = ['<svg class="chart map" viewBox="0 0 %d %d" role="img" aria-label="Open models by country">' % (width, int(20 + (ymax - ymin) * s))]
    for name, polys in geo.items():
        n = len(by.get(name, []))
        d = ''.join('M' + 'L'.join('%.1f %.1f' % (width / 2 + x * s, oy - y * s) for x, y in (proj(lo, la) for lo, la in ring)) + 'Z'
                    for ring in polys)
        labs = sorted({m['lab'] for m in by.get(name, [])})
        tip = '%s: %d open model%s%s' % ({'United States of America': 'United States'}.get(name, name), n, 's' * (n != 1),
                                          ('\n' + ', '.join(labs)) if labs else '')
        out.append('<path d="%s" fill="%s" stroke="#fff" stroke-width=".6" class="%s"><title>%s</title></path>'
                   % (d, color(n), 'has' if n else 'none', e(tip)))
    out.append('</svg>')
    missing = [c for c in by if c not in geo]
    if missing:
        fail('countries not on the map: %s (add to ALIASES)' % missing)
    labels = ['%d–%d' % (b, bins[i + 1] - 1) if i + 1 < len(bins) and bins[i + 1] - 1 > b else str(b) if i + 1 < len(bins) else '%d+' % b
              for i, b in enumerate(bins)]
    legend = '<div class="legend seq">%s</div>' % ''.join('<span><i style="background:%s"></i>%s</span>' % (BLUE[i + 1], l)
                                                          for i, l in enumerate(labels))
    counts = sorted(((len(v), c) for c, v in by.items()), reverse=True)
    top = ''.join('<li><span>%s</span><b>%d</b></li>' % (e({'United States of America': 'United States'}.get(c, c)), n)
                  for n, c in counts[:10])
    return '<div class="mapwrap"><div>%s%s</div><ol class="toplist">%s</ol></div>' % (''.join(out), legend, top)


# ---------- table ----------

def table(models, order):
    key, rev = {'new': (lambda m: (m['released'], m['downloads']), True),
                'used': (lambda m: (m['downloads'], m['released']), True),
                'updated': (lambda m: (m['updated'], m['released']), True),
                'small': (lambda m: (m['total'] or 1e9, m['released']), False),
                'large': (lambda m: (m['total'] or -1, m['released']), True)}[order]
    out = ['<table class="models"><thead><tr><th>Model</th><th>Type</th><th class="num">Parameters</th>'
           '<th class="num">Memory<span>int4 weights</span></th><th>Openness</th><th>Released</th>'
           '<th class="num">Downloads<span>30 days</span></th></tr></thead><tbody>']
    for m in sorted(models, key=key, reverse=rev):
        ev = ('<a href="%s">%s</a>' % (e(m['openness_evidence']), LEVEL_NAME[m['openness']])
              if m['openness_evidence'].startswith('http') else LEVEL_NAME[m['openness']])
        mem = ('<span title="int8 %s · bf16 %s">%s</span>' % (fmt_gb(m['gb']['int8']), fmt_gb(m['gb']['bf16']), fmt_gb(m['gb']['int4']))
               if m['gb'] else '–')
        out.append('<tr class="row o-%s f-%s a-%s k-%s y-%s"><td><a href="%s">%s</a><small>%s · %s · %s</small></td><td>%s</td>'
                   '<td class="num">%s%s</td><td class="num">%s</td><td><span class="badge lv-%s">%s</span></td><td>%s</td>'
                   '<td class="num">%s</td></tr>'
                   % (m['openness'], m['tier'], m['arch'], m['kind'], m['year'], e(link(m)), e(m['model']), e(m['lab']),
                      e(m['country']), e(short(m['license'], 24)), ARCH_NAME[m['arch']], fmt_params(m['total']) if m['total'] else '–',
                      '<small> · %s active</small>' % fmt_params(m['active']) if m['active'] else '', mem, m['openness'], ev,
                      m['released'], fmt_n(m['downloads']) if m['downloads'] else '–'))
    out.append('</tbody></table>')
    return ''.join(out)


# ---------- pages ----------

def radios(name, keys, default='all'):
    return ''.join('<input type="radio" name="%s" id="%s-%s" class="sr"%s>' % (name, name, k, ' checked' if k == default else '')
                   for k in keys)


def seg(label, name, items):
    return '<div class="seg-ctl"><b>%s</b>%s</div>' % (label, ''.join('<label for="%s-%s">%s</label>' % (name, k, n) for k, n in items))


def shell(title, pre, body, active):
    # Keep each native radio at its visible label so focusing it never targets the page header.
    for control, key in re.findall(r'(<input [^>]*id="([^"]+)"[^>]*>)', pre):
        label = '<label for="%s">' % key
        body = body.replace(label, label + control)
    nav = ''.join('<a href="%s"%s>%s</a>' % (h, ' class="on"' if n == active else '', n)
                  for h, n in (('index.html', 'Overview'), ('models.html', 'Models'), ('benchmarks.html', 'Benchmarks'),
                               ('access.html', 'Access'), ('index.html#contribute', 'Contribute')))
    return ('<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
            '<title>%s</title><meta name="description" content="Open models: how open each one is, how big it is, what it takes to run, '
            'and how it scores."><link rel="stylesheet" href="style.css?v=4"></head><body>%s<header class="top"><div class="wrap bar">'
            '<a class="brand" href="index.html">Open Models</a><nav>%s</nav></div></header>%s</body></html>') % (e(title), '', nav, body)


def index_page(models):
    legend = '<div class="legend">%s<span><i class="ringkey"></i>open data and code</span></div>' % ''.join(
        '<span><i style="background:%s"></i>%s</span>' % (col, n) for _, n, col in ARCHS)
    body = '''<main>
<section class="hero"><div class="wrap">
<h1>Open Models</h1>
<p class="lede">I’d love to see more of us building AI in the open. The ability to train, study and improve these models is increasingly concentrated in a handful of companies. I think we need more community efforts that bring universities, independent researchers and developers together to share that work.</p>
<p class="lede">A lot of models get called open, but what you get varies quite a bit. Sometimes you can download the weights and run the model yourself. Other teams also share their training code, data and recipes. Even then, the license can limit what you can build or share.</p>
<p class="lede">So I put these models in one place to make it easier to see what’s available, how they perform and what you’d need to run them. I hope you’ll discover a few projects you’d like to contribute to along the way. I’ll keep this updated, and PRs are very welcome :)</p>
<div class="figure">%s%s<p class="sub"><b>Figure 1.</b> Every model here by size and release date. Other includes diffusion models and hybrids such as Falcon-H1. Hybrids with routed experts appear under MoE. Click a dot for the model card.</p></div>
</div></section>
<section id="map"><div class="wrap"><div class="head"><h2>Where they come from</h2></div>%s<p class="sub"><b>Figure 2.</b> Open models here by the lab's home country. Hover a country for its labs.</p></div></section>
<section id="contribute"><div class="wrap"><div class="head"><h2>Contribute</h2></div>
<p>Know a model I missed or spotted a mistake? I’d love your help keeping this up to date.</p>
<ul>
<li>Check the <a href="https://github.com/Robertboy18/open-models/blob/main/CONTRIBUTING.md">contribution guide</a> and find the right <a href="https://github.com/Robertboy18/open-models/tree/main/data">CSV file</a>.</li>
<li>Add a model or correct an entry. Include a link to the model card, paper or release so others can check it.</li>
<li>Open a <a href="https://github.com/Robertboy18/open-models/pulls">pull request</a>. The site updates automatically when it’s merged.</li>
</ul>
<p>You can also <a href="data.json">download the data as JSON</a> for your own projects.</p>
<h3>Sources</h3>
<ul>
<li><b>Openness.</b> I drew on the <a href="https://isitopen.ai/">Model Openness Framework</a> and the <a href="https://osai-index.eu/">European Open Source AI Index</a> for the three categories.</li>
<li><b>Model details.</b> Parameter counts, licenses and download figures come from <a href="https://huggingface.co/models">Hugging Face</a>.</li>
<li><b>Text Arena.</b> LMArena (Arena Intelligence, Inc.), <a href="https://huggingface.co/datasets/lmarena-ai/leaderboard-dataset">Arena Leaderboard Dataset</a>, <a href="https://creativecommons.org/licenses/by/4.0/">CC BY 4.0</a>. I rounded ratings to the nearest integer.</li>
<li><b>Capabilities Index.</b> Epoch AI, <a href="https://epoch.ai/benchmarks">Capabilities &amp; benchmarking</a>, <a href="https://creativecommons.org/licenses/by/4.0/">CC BY 4.0</a>.</li>
<li><b>Lab benchmarks.</b> Each bar links to the model card or report where the lab published its score.</li>
<li><b>Map outlines.</b> <a href="https://www.naturalearthdata.com/">Natural Earth</a> (public domain).</li>
</ul>
<p class="sub">Made using AI. If something looks off, please <a href="https://github.com/Robertboy18/open-models/issues">flag it on GitHub</a>.</p></div></section>
</main>''' % (legend, hero_figure(models), world_map(models))
    return shell('Open Models', '', body, 'Overview')


def models_page(models):
    pre = (radios('sort', [k for k, _ in SORTS], 'new') +
           radios('arch', ['all'] + [k for k, _, _ in ARCHS]) + radios('mk', ['all'] + [k for k, _ in KINDS]) +
           radios('lvl', ['all'] + [k for k, _, _ in LEVELS]) + radios('fit', ['all', 'laptop', 'gpu', 'node']) +
           radios('yr', ['all'] + [k for k, _ in YEARS]))
    controls = '<div class="controls">%s%s%s%s%s%s</div>' % (
        seg('Sort', 'sort', SORTS), seg('Type', 'arch', [('all', 'All')] + [(k, n) for k, n, _ in ARCHS]),
        seg('Made by', 'mk', [('all', 'All')] + KINDS), seg('Openness', 'lvl', [('all', 'All')] + [(k, 'Open development + open source' if k == 'development' else n) for k, n, _ in LEVELS]),
        seg('Runs on', 'fit', [('all', 'Any'), ('laptop', 'Laptop'), ('gpu', 'One GPU'), ('node', 'One server')]),
        seg('Year', 'yr', [('all', 'All')] + YEARS))
    tables = ''.join('<div class="sorted s-%s">%s</div>' % (k, table(models, k)) for k, _ in SORTS)
    body = '''<main><section id="models"><div class="wrap"><h1>Models</h1>
<p>Popular ranks models by Hugging Face downloads over the last 30 days.</p>
<p class="sub">Other includes diffusion models and hybrids such as Falcon-H1. Hybrids with routed experts appear under MoE.</p>
<form role="search" hidden>
<input type="search" aria-label="Search by model, lab or country" placeholder="Model, lab or country">
<button>Search</button><button type="reset">Reset</button>
</form>
%s<p role="status" aria-live="polite"></p><div class="tablewrap">%s</div>
<p class="sub">Memory counts the weights at int4; hover it for int8 and bf16. Long contexts need more for the KV cache. Downloads are from Hugging Face. Data as of %s.</p></div></section>
</main>
<script>
const form = document.querySelector('form')
const field = form.querySelector('input')
const statusLine = document.querySelector('[role=status]')
const groups = [...document.querySelectorAll('.sorted')].map(group =>
  [...group.querySelectorAll('.row')].map(row => [row, row.cells[0].textContent.toLowerCase()]))
function filterModels() {
  const terms = field.value.toLowerCase().trim().split(' ').filter(Boolean)
  const rows = groups.find(group => group[0][0].closest('.sorted').offsetWidth)
  if (!rows) return
  for (const [row, text] of rows) row.hidden = !terms.every(term => text.includes(term))
  const count = rows.filter(([row]) => row.offsetHeight).length
  statusLine.textContent = count ? count + (count === 1 ? ' model' : ' models') : 'No matches. Try another search or reset the filters.'
}
form.hidden = false
form.oninput = filterModels
form.onsubmit = event => { event.preventDefault(); filterModels() }
form.onreset = () => {
  document.querySelectorAll('.sr').forEach(input => input.checked = input.defaultChecked)
  requestAnimationFrame(filterModels)
}
document.addEventListener('change', filterModels)
if (location.hash === '#popular') document.getElementById('sort-used').checked = true
window.addEventListener('pageshow', filterModels)
filterModels()
</script>''' % (controls, tables, date.today().isoformat())
    return shell('Models · Open Models', pre, body, 'Models')


def bench_page(models):
    rank_metrics = [('arena', 'Text arena score', 'LMArena'), ('eci', 'Epoch Capabilities Index', 'Epoch AI')]
    pre = (radios('met', [k for k, _, _ in rank_metrics], 'arena') + radios('kind', ['all', 'company', 'research']))
    panels = ''.join('<div class="kp m-%s k-%s">%s</div>' % (mk, kk, ranking(models, metric, None if kk == 'all' else kk))
                     for mk, metric, _ in rank_metrics for kk in ('all', 'company', 'research'))
    rank = ('<section id="ranking"><div class="wrap"><div class="head"><h2>Best open models</h2><div class="rank-ctl">%s%s</div></div>%s'
            '<p class="sub">Independent scores, top 20. LMArena ranks models by human preference votes (text, style control); '
            'its bars start at a baseline, since only differences matter. Epoch AI\'s Capabilities Index combines many benchmarks. '
            'Hover a bar for details, click it for the source. For more evaluations see <a href="https://artificialanalysis.ai/models/open-source">Artificial Analysis</a>.</p>'
            '</div></section>') % (
        seg('Source', 'met', [(k, src) for k, _, src in rank_metrics]),
        seg('Made by', 'kind', [('all', 'All')] + KINDS), panels)
    c = Counter((s['task'], s['bench']) for m in models for s in m['scores'])
    pre += radios('task', [t for t, _ in TASKS], 'math')
    tabs = '<div class="tabs">%s</div>' % ''.join('<label for="task-%s">%s</label>' % (t, n) for t, n in TASKS)
    panels = ''
    for t, n in TASKS:
        benches = [b for (tt, b), k in c.most_common() if tt == t and k >= 4]
        charts = ''.join('<div class="bench"><h3>%s</h3>%s</div>' % (e(b), bench_chart(models, b)) for b in benches)
        panels += '<div class="panel p-%s">%s</div>' % (t, charts or '<p class="sub">No scores yet.</p>')
    body = '''<main><section class="hero small"><div class="wrap"><h1>Benchmarks</h1>
<p class="lede">Compare independent evaluations below, then explore the scores labs report by task. Labs use different settings, so treat their scores as a guide.</p></div></section>
%s<section><div class="wrap"><div class="head"><h2>By task</h2>%s</div><div class="grid2">%s</div></div></section></main>''' % (rank, tabs, panels)
    return shell('Benchmarks · Open Models', pre, body, 'Benchmarks')


def access_page(models):
    from urllib.parse import quote
    rows = []
    for m in sorted(models, key=lambda m: m['model'].casefold()):
        if not m['hf_id']:
            continue
        url = e(link(m))
        rows.append(f"""<li><div><a href="{url}">{e(m['model'])}</a><small>{e(m['hf_id'])}</small></div>
<a href="{url}/tree/main">Files</a>
<a href="https://openrouter.ai/models?q={quote(m['model'])}">Search OpenRouter ↗</a></li>""")
    body = '''<main id="access"><section class="hero small"><div class="wrap">
<h1>Access models</h1>
<p class="lede">Want to try a model, call it from Python or run the weights yourself? Here’s where I’d start.</p>
<p><a href="#files">Find a specific model ↓</a></p>
<div class="routes">
<article><h2>Try a model in chat</h2>
<p><a href="https://openrouter.ai/chat">OpenRouter Chat</a> lets you compare answers from several models side by side.</p>
<p>For math, <a href="https://www.openmathmodel.org/">SAIR Open Math OS</a> offers a shared research workspace with models including Kimi K3.1 Pro, DeepSeek V4.1 Flash and GLM 5.3 Flash.</p>
<a href="https://os.openmathmodel.org/">Open the app</a> · <a href="https://apply.openmathmodel.org/">Apply for a team</a></article>
<article><h2>Use a hosted API</h2>
<p>Check <a href="https://openrouter.ai/models">OpenRouter</a> for prices and context limits, or use <a href="https://huggingface.co/inference/models">Hugging Face Inference Providers</a> to see who serves a checkpoint.</p>
<p>For a direct API, check the model lists at <a href="https://www.together.ai/models">Together AI</a>, <a href="https://fireworks.ai/models">Fireworks AI</a> and <a href="https://console.groq.com/docs/models">Groq</a>.</p></article>
<article><h2>Deploy on cloud GPUs</h2>
<p>If you need a dedicated endpoint, <a href="https://modal.com/docs/examples/llm_endpoint">Modal Endpoints</a> walks you through serving open weights behind an OpenAI-compatible API.</p>
<p>For control over the server configuration, follow <a href="https://modal.com/docs/examples/vllm_inference">Modal’s vLLM example</a>. Check GPU costs and scaling settings before deploying.</p></article>
<article><h2>Run locally</h2>
<p>Start with the <a href="models.html">hardware filters</a> to narrow down what fits. Leave room for the context window and runtime overhead.</p>
<p>Look for a packaged version in <a href="https://ollama.com/library">Ollama</a> or download files from the Hugging Face repositories below. Check the model card for license and access requirements.</p></article>
</div></div></section>
<section id="files"><div class="wrap"><h2>Find a model</h2>
<p>Each name opens its Hugging Face model card. OpenRouter links search its catalog. Availability, versions and prices vary by provider.</p>
<form role="search" hidden><input type="search" aria-label="Find a model or repository" placeholder="Try Marin, Qwen or DeepSeek"><button>Search</button><button type="reset">Reset</button></form>
<p role="status"></p><ul class="downloads">''' + ''.join(rows) + '''</ul></div></section></main>
<script>
const form = document.querySelector('form')
const rows = [...document.querySelectorAll('.downloads li')]
function search() {
  const normalize = text => text.toLowerCase().replace(/[^a-z0-9]/g, '')
  const query = normalize(form.querySelector('input').value)
  let count = 0
  for (const row of rows) {
    row.hidden = !normalize(row.firstElementChild.textContent).includes(query)
    if (!row.hidden) count++
  }
  document.querySelector('[role=status]').textContent = count ? count + (count === 1 ? ' repository' : ' repositories') : 'No matches. Try a shorter name.'
}
form.hidden = false
form.oninput = search
form.onsubmit = event => { event.preventDefault(); search() }
form.onreset = () => requestAnimationFrame(search)
window.addEventListener('pageshow', search)
search()
</script>'''
    return shell('Access · Open Models', '', body, 'Access')


def main():
    models = load()
    if not models:
        fail('no models in data/')
    if DIST.exists():
        shutil.rmtree(DIST)
    DIST.mkdir()
    shutil.copytree(ROOT / 'site' / 'fonts', DIST / 'fonts')
    shutil.copy(ROOT / 'site' / 'style.css', DIST / 'style.css')
    (DIST / 'index.html').write_text(index_page(models), encoding='utf-8')
    (DIST / 'access.html').write_text(access_page(models), encoding='utf-8')
    (DIST / 'models.html').write_text(models_page(models), encoding='utf-8')
    (DIST / 'benchmarks.html').write_text(bench_page(models), encoding='utf-8')
    keep = MODEL_COLS + ['arch', 'kind', 'year', 'downloads', 'updated', 'scores', 'indep']
    (DIST / 'data.json').write_text(json.dumps([{k: m[k] for k in keep} for m in models], indent=1, ensure_ascii=False))
    print('%d models, %d lab scores, %d independent scores' % (len(models), sum(len(m['scores']) for m in models),
                                                              sum(len(m['indep']) for m in models)))


if __name__ == '__main__':
    main()
