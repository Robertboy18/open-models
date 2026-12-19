"""Fetch Hugging Face metadata (downloads in the last 30 days, likes, created and last-modified dates) for every
hf_id in data/*.csv and write data/hf.json. Standard library only."""
import csv, json, time, urllib.parse, urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def fetch(repo):
    url = 'https://huggingface.co/api/models/%s?expand[]=downloads&expand[]=likes&expand[]=createdAt&expand[]=lastModified' % (
        urllib.parse.quote(repo, safe='/'))
    req = urllib.request.Request(url, headers={'User-Agent': 'open-models-directory'})
    for attempt in range(3):
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                return json.load(r)
        except Exception as e:
            err = e
            time.sleep(2 + 3 * attempt)
    raise RuntimeError('%s: %s' % (repo, err))


def main():
    ids = sorted({row['hf_id'] for f in (ROOT / 'data' / n for n in ('us.csv', 'china.csv', 'world.csv')) if f.exists()
                  for row in csv.DictReader(f.open(encoding='utf-8')) if row['hf_id']})
    out = {}
    for repo in ids:
        d = fetch(repo)
        out[repo] = {k: d.get(k) for k in ('downloads', 'likes', 'createdAt', 'lastModified')}
    (ROOT / 'data' / 'hf.json').write_text(json.dumps(out, indent=1, sort_keys=True) + '\n')
    print(len(out), 'models refreshed')


if __name__ == '__main__':
    main()
