"""Model pages, the what-can-I-run page and the methodology page. Called from build.py.

Reads data/components.csv (openness checklist and plain-language license, one row per model) and data/kv.json
(KV-cache size per token, written by kvcache.py). Both are optional: missing values show as not checked.
Standard library only; the run page uses CSS :has() like the rest of the site, no JavaScript.
"""
import csv, html, json, re, urllib.parse
from datetime import date
from pathlib import Path

from kvcache import kv_gb

ROOT = Path(__file__).resolve().parent
REPO_URL = 'https://github.com/Robertboy18/open-models'
e = lambda s: html.escape(str(s), quote=True)

ITEMS = [('weights', 'Weights'), ('training_code', 'Training code'), ('training_data', 'Training data'),
         ('data_recipe', 'Data recipe'), ('eval_code', 'Evaluation code'), ('tech_report', 'Technical report')]
COMMERCIAL = {'yes': 'Commercial use allowed', 'no': 'Non-commercial only', 'conditional': 'Commercial use with conditions'}

HARDWARE = [('l16', 'Laptop, 16 GB', 16 * 0.75), ('l32', 'Laptop, 32 GB', 32 * 0.75), ('m64', 'Mac, 64 GB', 64 * 0.75),
            ('m128', 'Mac, 128 GB', 128 * 0.75), ('g24', 'One 24 GB GPU', 24 * 0.95), ('g80', 'One 80 GB GPU', 80 * 0.95),
            ('s640', 'Server, 8 × 80 GB', 640 * 0.95)]
PRECISION = [('q4', '4-bit', 0.5), ('q8', '8-bit', 1.0), ('bf16', '16-bit', 2.0)]
CONTEXT = [('c8', '8k tokens', 8192), ('c32', '32k tokens', 32768), ('c128', '128k tokens', 131072)]
OVERHEAD = 1.10  # runtime buffers and activations on top of the weights


def page_slug(m):
    return re.sub(r'[^a-z0-9]+', '-', (m['hf_id'] or m['model']).lower()).strip('-')


def enrich(models):
    comps = {}
    p = ROOT / 'data' / 'components.csv'
    if p.exists():
        for r in csv.DictReader(p.open(encoding='utf-8')):
            comps[(r.get('hf_id') or '').strip() or r.get('model', '').strip()] = {k: (v or '').strip() for k, v in r.items()}
    kv = json.loads((ROOT / 'data' / 'kv.json').read_text()) if (ROOT / 'data' / 'kv.json').exists() else {}
    seen = set()
    for m in models:
        m['page'] = 'model-%s.html' % page_slug(m)
        if m['page'] in seen:
            raise SystemExit('build failed: two models share the page %s' % m['page'])
        seen.add(m['page'])
        c = comps.get(m['hf_id'] or m['model'], {})
        m['comp'] = c
        if c:
            code, data = c.get('training_code', '').startswith('http'), c.get('training_data', '').startswith('http')
            implied = 'source' if code and data and c.get('license_commercial') == 'yes' else 'development' if code and data else 'weights'
            if implied != m['openness']:
                raise SystemExit('build failed: %s is listed as %s but its checklist in components.csv says %s'
                                 % (m['model'], m['openness'], implied))
        m['kv'] = kv.get(m['hf_id'])
    return models


def need_gb(m, bytes_per_param, tokens):
    if not m['total']:
        return None
    w = m['total'] * bytes_per_param * OVERHEAD
    k = kv_gb(m['kv'], tokens) if m['kv'] else 0.0
    return w + k


def fmt_gb(g):
    return ('%.0f GB' % g if g >= 10 else '%.1f GB' % g) if g < 1000 else '%.1f TB' % (g / 1000)


def checklist(m):
    c, rows = m['comp'], []
    for key, name in ITEMS:
        if key == 'weights':
            url = 'https://huggingface.co/' + m['hf_id'] if m['hf_id'] else ''
            state, val = 'yes', url
        else:
            v = c.get(key, '')
            if not c:
                state, val = 'unknown', ''
            elif v.startswith('partial:'):
                state, val = 'partial', v[8:]
            elif v.startswith('http'):
                state, val = 'yes', v
            else:
                state, val = 'no', ''
        mark = {'yes': '✓', 'partial': '◐', 'no': '✗', 'unknown': '?'}[state]
        text = {'yes': 'released', 'partial': 'partly released', 'no': 'not released', 'unknown': 'not checked yet'}[state]
        rows.append('<li class="ck ck-%s"><span class="mark" aria-hidden="true">%s</span><b>%s</b> %s</li>' % (
            state, mark, name, '<a href="%s">%s</a>' % (e(val), text) if val else text))
    return '<ul class="checklist">%s</ul>' % ''.join(rows)


def license_line(m):
    c = m['comp']
    kind = COMMERCIAL.get(c.get('license_commercial', ''), '')
    name = m['license'] or 'unknown'
    url = c.get('license_url', '')
    head = '<a href="%s">%s</a>' % (e(url), e(name)) if url.startswith('http') else e(name)
    return '%s%s%s' % (head, ' · ' + kind if kind else '', '. ' + e(c['license_terms']) if c.get('license_terms') else '')


def issue_link(m):
    q = urllib.parse.urlencode({'title': 'Correction: %s' % m['model'],
                                'body': 'Model: %s\nPage: %s\n\nWhat is wrong:\n\nSource for the right value:\n' % (m['model'], m['page'])})
    return '%s/issues/new?%s' % (REPO_URL, q)


def model_page(m, LEVEL_NAME, ARCH_NAME, fmt_params):
    facts = [('Lab', '%s · %s' % (e(m['lab']), e(m['country']))), ('Released', m['released']),
             ('Type', ARCH_NAME[m['arch']]),
             ('Parameters', (fmt_params(m['total']) if m['total'] else '–') + (' · %s active' % fmt_params(m['active']) if m['active'] else '')),
             ('Context', ('%dk tokens' % round(m['ctx'] / 1024) if m['ctx'] >= 1024 else '%d tokens' % m['ctx']) if m['ctx'] else '–'), ('Openness', LEVEL_NAME[m['openness']]),
             ('License', license_line(m))]
    if m['hf_id']:
        facts.append(('Hugging Face', '<a href="https://huggingface.co/%s">%s</a>' % (e(m['hf_id']), e(m['hf_id']))))
    rows = ''.join('<tr><th>%s</th><td>%s</td></tr>' % (k, v) for k, v in facts)
    mem = ''
    if m['total']:
        head = ''.join('<th class="num">%s</th>' % n for _, n, _ in CONTEXT)
        body = ''.join('<tr><th>%s weights<span>%s</span></th>%s</tr>' % (
            n, fmt_gb(m['total'] * b), ''.join('<td class="num">%s</td>' % fmt_gb(need_gb(m, b, t)) for _, _, t in CONTEXT))
            for _, n, b in PRECISION)
        note = ('KV cache from config.json (%s, %d of %d layers keep a full cache).' % (
            m['kv']['method'], m['kv']['full_layers'], m['kv']['layers']) if m['kv'] else
            'The config could not be read, so this counts the weights only.')
        mem = ('<h2>Memory to run it</h2><table class="mem-t"><thead><tr><th>Precision</th>%s</tr></thead><tbody>%s</tbody></table>'
               '<p class="sub">One sequence at each context length: weights plus 10%% for runtime buffers, plus the KV cache in bf16. %s</p>'
               % (head, body, note))
    sc = ''
    if m['indep'] or m['scores']:
        li = ''.join('<li>%s: <b>%g</b> <a href="%s">%s</a></li>' % (e(s['metric']), s['value'], e(s['url']), e(s['source']))
                     for s in m['indep'] if s['metric'] in ('Text arena score', 'Epoch Capabilities Index'))
        li += ''.join('<li>%s: <b>%g</b>%s <a href="%s">lab report</a></li>' % (
            e(s['bench']), s['score'], ' <small>(%s)</small>' % e(s['setting']) if s['setting'] else '', e(s['src']))
            for s in sorted(m['scores'], key=lambda s: (s['task'], s['bench'])))
        sc = '<h2>Scores</h2><ul class="scores">%s</ul>' % li
    checked = m['comp'].get('checked') or ''
    return '''<main><section class="hero small"><div class="wrap"><p class="crumb"><a href="models.html">Models</a></p><h1>%s</h1></div></section>
<section><div class="wrap two">
<div><table class="facts">%s</table>%s</div>
<div><h2>What is released</h2>%s<p class="sub">%s</p>%s</div>
</div></section>
<section><div class="wrap"><p class="sub">%s<a href="%s">Report a mistake</a> · <a href="methodology.html">How this is checked</a></p></div></section></main>''' % (
        e(m['model']), rows, mem, checklist(m),
        e(m['comp'].get('notes', '')), sc, ('Last checked %s. ' % checked) if checked else '', e(issue_link(m)), )


def run_page(models, fmt_params, LEVEL_NAME):
    pre = ''.join('<input type="radio" name="hw" id="hw-%s" class="sr"%s>' % (k, ' checked' if k == 'l32' else '') for k, _, _ in HARDWARE)
    pre += ''.join('<input type="radio" name="pr" id="pr-%s" class="sr"%s>' % (k, ' checked' if k == 'q4' else '') for k, _, _ in PRECISION)
    pre += ''.join('<input type="radio" name="cx" id="cx-%s" class="sr"%s>' % (k, ' checked' if k == 'c8' else '') for k, _, _ in CONTEXT)
    seg = lambda label, name, items: '<div class="seg-ctl"><b>%s</b>%s</div>' % (
        label, ''.join('<label for="%s-%s">%s</label>' % (name, k, n) for k, n, _ in items))
    rows = []
    for m in sorted((m for m in models if m['total']), key=lambda m: -m['total']):
        ok = []
        cells = []
        for pk, pn, b in PRECISION:
            for ck, cn, t in CONTEXT:
                need = need_gb(m, b, t)
                for hk, hn, cap in HARDWARE:
                    if need <= cap:
                        ok.append('ok-%s-%s-%s' % (hk, pk, ck))
                cells.append('<td class="num need n-%s-%s">%s</td>' % (pk, ck, fmt_gb(need)))
        if not ok:
            continue
        rows.append('<tr class="r %s"><td><a href="%s">%s</a><small>%s · %s%s</small></td><td class="num">%s</td>%s<td>%s</td></tr>' % (
            ' '.join(ok), e(m['page']), e(m['model']), e(m['lab']), LEVEL_NAME[m['openness']], '' if m['kv'] else ' · weights only',
            fmt_params(m['total']), ''.join(cells), e(m['comp'].get('license_commercial', '') and COMMERCIAL[m['comp']['license_commercial']] or '–')))
    table = ('<table class="models run"><thead><tr><th>Model</th><th class="num">Parameters</th><th class="num">Memory needed</th>'
             '<th>License</th></tr></thead><tbody>%s</tbody></table>' % ''.join(rows))
    body = '''<main><section class="hero small"><div class="wrap"><h1>What can I run?</h1>
<p class="lede">Pick your machine, how many bits per weight, and how long a context you need. The list shows the models that fit, biggest first.</p></div></section>
<section><div class="wrap"><div class="controls">%s%s%s</div><p role="status" class="sub fitcount"></p><div class="tablewrap">%s</div>
<p class="sub">Memory needed is the weights plus 10%% for runtime buffers, plus the KV cache for one sequence in bf16, computed from each model's config.json. Laptops and Macs can give about three quarters of their memory to a model, and a GPU about 95%%. Real numbers vary with the runtime, the batch size and the quantization format, so leave some room. <a href="methodology.html#memory">How this is computed</a>.</p></div></section></main>''' % (
        seg('Machine', 'hw', HARDWARE), seg('Precision', 'pr', PRECISION), seg('Context', 'cx', CONTEXT), table)
    css = ''.join('body:has(#hw-%s:checked):has(#pr-%s:checked):has(#cx-%s:checked) tr.r:not(.ok-%s-%s-%s){display:none}\n' % (
        h, p, c, h, p, c) for h, _, _ in HARDWARE for p, _, _ in PRECISION for c, _, _ in CONTEXT)
    css += ''.join('body:has(#pr-%s:checked):has(#cx-%s:checked) .need.n-%s-%s{display:table-cell}\n' % (p, c, p, c)
                   for p, _, _ in PRECISION for c, _, _ in CONTEXT)
    return pre, body, '<style>.need{display:none}\n%s</style>' % css


def methodology_page(n_models, n_comp, n_kv):
    return '''<main><section class="hero small"><div class="wrap"><h1>How this is checked</h1>
<p class="lede">Every number on this site comes from a source you can open, and every model page says when it was last checked. Here's where each part comes from and what it does not cover.</p></div></section>
<section><div class="wrap prose">
<h2 id="openness">Openness</h2>
<p>For each model I check six things: the weights, the training code, the training data, a data recipe detailed enough to rebuild the data, the evaluation code, and a technical report. Each gets a link when it is released, or is marked not released. A paper that describes the data is not released data, and a modeling file or fine-tuning example is not training code.</p>
<p>The three levels follow from the checklist and the license. <b>Open weights</b> means you can download and run the weights. <b>Open development</b> means the training code, data and recipe are public too, but the license limits how you can use or change the model. <b>Open source</b> means all of that, under a license that lets anyone use, change and share it. The levels follow the spirit of the <a href="https://isitopen.ai/">Model Openness Framework</a> and the <a href="https://osai-index.eu">European Open Source AI Index</a>.</p>
<h2 id="license">Licenses</h2>
<p>Each license is summarized in one line: whether commercial use is allowed, allowed with conditions (user or revenue caps, region limits, use restrictions, naming rules), or not allowed. The summary links to the license text, which is what counts.</p>
<h2 id="memory">Memory</h2>
<p>Parameter counts come from the safetensors metadata on Hugging Face, or from the model card when that is missing. Memory for the weights is the parameter count times 0.5, 1 or 2 bytes for 4-, 8- and 16-bit weights. A mixture-of-experts model needs all of its parameters in memory, not just the active ones.</p>
<p>The KV cache is computed from each model's config.json: two values (key and value) per head per layer, for the layers that keep a full cache. Sliding-window layers keep at most their window, latent-attention models keep their compressed latent, and linear-attention or state-space layers keep a small fixed state that is left out. %d of %d models have a config the script can read; the rest show the weights only.</p>
<h2 id="scores">Scores</h2>
<p>The ranking uses independent evaluations whose data license allows reuse: LMArena's leaderboard dataset and Epoch AI's benchmarking data, both CC BY 4.0. The benchmarks page shows the scores each lab reports for its own models, which are run with different settings and link to their source.</p>
<h2 id="coverage">What is missing</h2>
<p>This covers %d models and their current generation, not every fine-tune or quantized copy. The openness checklist has been filled in for %d of them so far. Many smaller and regional models have no independent scores yet. If something is missing or wrong, every model page has a link to report it, and pull requests are very welcome.</p>
<h2 id="updates">Updates</h2>
<p>Hugging Face downloads and dates refresh every week. Everything else changes through pull requests, and each model page shows the date it was last checked.</p>
</div></section></main>''' % (n_kv, n_models, n_models, n_comp)
