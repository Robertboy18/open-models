"""KV-cache size per token for every model, read from its config.json on Hugging Face. Writes data/kv.json.

bytes per token (bf16 cache, 2 bytes per value), summed over the layers that keep a cache:
  standard / grouped-query attention: 2 (K and V) * kv_heads * head_dim * 2 bytes
  multi-head latent attention (DeepSeek style): (kv_lora_rank + qk_rope_head_dim) * 2 bytes
Sliding-window layers hold at most `sliding_window` tokens; linear-attention and state-space layers keep a fixed-size
state, which is left out. Models whose config cannot be read (gated, missing) get no entry, and the site falls back to
weights only. Standard library only.
"""
import csv, json, time, urllib.error, urllib.parse, urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def get(repo):
    url = 'https://huggingface.co/%s/resolve/main/config.json' % urllib.parse.quote(repo, safe='/')
    req = urllib.request.Request(url, headers={'User-Agent': 'open-models-directory'})
    for attempt in range(3):
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                return json.load(r)
        except urllib.error.HTTPError as e:
            if e.code in (401, 403, 404):
                return None
            time.sleep(2 + 3 * attempt)
        except Exception:
            time.sleep(2 + 3 * attempt)
    return None


def first(c, *keys):
    for k in keys:
        if c.get(k) is not None:
            return c[k]
    return None


def analyse(cfg):
    c = cfg
    for k in ('text_config', 'llm_config', 'language_config', 'thinker_config'):
        if isinstance(cfg.get(k), dict) and first(cfg[k], 'num_hidden_layers', 'n_layer', 'num_layers'):
            c = cfg[k]
            break
    layers = first(c, 'num_hidden_layers', 'n_layer', 'num_layers', 'n_layers')
    if not layers:
        return None
    heads = first(c, 'num_attention_heads', 'n_head', 'num_heads')
    kv_heads = first(c, 'num_key_value_heads', 'num_kv_heads', 'n_kv_heads', 'multi_query_group_num') or heads
    hidden = first(c, 'hidden_size', 'd_model', 'n_embd')
    head_dim = first(c, 'head_dim', 'kv_channels') or (hidden // heads if hidden and heads else None)
    # which layers keep a full cache
    types = c.get('layer_types') or []
    full = sum(1 for t in types if 'full' in str(t) or t == 'attention') if types else None
    sliding = sum(1 for t in types if 'sliding' in str(t)) if types else 0
    pattern = c.get('hybrid_override_pattern')  # Nemotron-H style: '*' attention, 'M' mamba, '-' mlp
    if isinstance(pattern, str):
        full, sliding = pattern.count('*'), 0
    interval = c.get('full_attention_interval')  # Qwen-Next style
    if full is None and isinstance(interval, int) and interval > 0:
        full = layers // interval
    if full is None:
        full = layers
    window = first(c, 'sliding_window') if sliding else None
    if c.get('kv_lora_rank'):
        per_layer = (c['kv_lora_rank'] + (c.get('qk_rope_head_dim') or 0)) * 2
        method = 'MLA'
    elif kv_heads and head_dim:
        per_layer = 2 * kv_heads * head_dim * 2
        method = 'GQA' if kv_heads != heads else 'MHA'
    else:
        return None
    return {'layers': layers, 'full_layers': full, 'sliding_layers': sliding, 'window': window,
            'bytes_per_token_full': per_layer * full, 'bytes_per_token_sliding': per_layer * sliding, 'method': method}


def kv_gb(entry, tokens):
    """GB of KV cache for one sequence of `tokens` tokens."""
    if not entry:
        return None
    b = entry['bytes_per_token_full'] * tokens
    if entry['sliding_layers'] and entry['window']:
        b += entry['bytes_per_token_sliding'] * min(tokens, entry['window'])
    return b / 1e9


def main():
    ids = sorted({r['hf_id'] for n in ('us.csv', 'china.csv', 'world.csv')
                  for r in csv.DictReader((ROOT / 'data' / n).open(encoding='utf-8')) if r['hf_id']})
    out, miss = {}, []
    for repo in ids:
        cfg = get(repo)
        a = analyse(cfg) if cfg else None
        if a:
            out[repo] = a
        else:
            miss.append(repo)
    (ROOT / 'data' / 'kv.json').write_text(json.dumps(out, indent=1, sort_keys=True) + '\n')
    print('%d configs read, %d without a usable config' % (len(out), len(miss)))
    for m in miss:
        print('  no config:', m)


if __name__ == '__main__':
    main()
