# Adding or fixing a model

Thanks for helping! Everything on the page comes from the CSV files in `data/`, so a pull request that edits one of them is all it takes.

## Models

Add a row to `data/us.csv`, `data/china.csv` or `data/world.csv`:

```
model,hf_id,lab,country,released,total_params_b,active_params_b,context,license,openness,openness_evidence,notes
```

- `hf_id` is the official Hugging Face repo (`org/name`). Leave it empty only if the weights are elsewhere, and put the link in `notes`.
- `total_params_b` is in billions, from the safetensors total on Hugging Face. `active_params_b` only for mixture-of-experts models.
- `released` is `YYYY-MM-DD`. `context` is the maximum context length in tokens.
- `openness` is `weights`, `development` or `source`:
  - `weights`: you can download and run the weights, but the training data or code isn't public.
  - `development`: the training code, data and recipe are public too, but the license limits use or changes.
  - `source`: all of that, under a license that lets anyone use, change and share it.
- `openness_evidence` links to the released data and code, or to the license for `weights`. A tech report that describes the data doesn't count as open data.

## Scores

Add rows to `data/<region>-scores.csv`:

```
hf_id,task,benchmark,score,setting,source_url
```

`task` is `math`, `coding`, `knowledge` or `agents`. Copy the number exactly as the lab reports it and link the exact card, report or post in `source_url`. Put the setting (thinking, with tools, pass@1 over 16 samples, ...) in `setting`.

## Other files

- `data/labs.csv` says whether each lab is a company or a research lab (universities, nonprofits and public institutes). A new lab needs a row here.
- `data/arch.csv` sets the architecture (dense, moe or diffusion) when it can't be read from the row.
- `data/components.csv` is the openness checklist and the plain-language license for each model: links to the released training code, training data, data recipe, evaluation code and technical report, whether commercial use is allowed, and the date it was checked. A model's `openness` level has to match its checklist, and the build checks this.
- `data/kv.json` is written by `python3 kvcache.py` from each model's config.json and gives the KV-cache size per token used on the Run it page.
- `data/independent.csv` holds scores from independent evaluators whose data license allows reuse (LMArena's leaderboard dataset and Epoch AI, both CC BY 4.0).

## Checking your change

Run `python3 build.py` with Python 3.10+ and open `dist/index.html` in a browser. The build stops with a message if a row is malformed. `python3 refresh.py` updates Hugging Face downloads and dates; the weekly job does this too.
