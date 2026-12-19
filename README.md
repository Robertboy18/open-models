# Open Models

Open models in one place: how open each one really is, how big it is, what it takes to run, and how it scores.

**Page:** https://robertboy18.github.io/open-models/

A lot of models are called open, but they're open in different ways. Open weights means you can download and run the model. Open development means the training code, data and recipe are public too. Open source means all of that, under a license that lets anyone use, change and share it. Most models people call open source are only open weights, and the page shows which is which.

The data lives in `data/` as plain CSV files, and every score links to where the lab reports it. I'll keep this updated, and pull requests are very welcome. See [CONTRIBUTING.md](CONTRIBUTING.md).

`python3 build.py` builds the page into `dist/` (standard library only). `python3 refresh.py` updates the Hugging Face downloads and dates. The data is also published as `data.json` on the page.
