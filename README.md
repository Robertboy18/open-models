# Open Models

[Overview](https://robertboy18.github.io/open-models/) · [Models](https://robertboy18.github.io/open-models/models.html) · [Benchmarks](https://robertboy18.github.io/open-models/benchmarks.html) · [Access](https://robertboy18.github.io/open-models/access.html)

I started this mostly for myself. Every few weeks I’d end up asking friends the same questions. What’s actually good for math or coding right now? Can I run it on one GPU? If I like it, can I see how it was trained and build on it?

Frontier labs have their own priorities, and those won’t always line up with what the research community needs. I’d love for more of us to have a say in what gets trained, what we evaluate and which tools stay available. One small thing I can do is keep track of the projects people are already building in the open and make them easier to find and use.

I’m especially interested in efforts like [Marin](https://github.com/marin-community/marin), where you can follow the training work, and [SAIR Open Math OS](https://www.openmathmodel.org/), where researchers can use hosted models together. If there’s a project or provider you’ve found useful, I’d love to hear about it :)

## Using the site

- **Models** lets you search by model, lab or country. Popular sorts by Hugging Face downloads over the last 30 days. Hardware estimates cover the weights at int4, so leave extra room for context and runtime overhead.
- **Benchmarks** separates independent evaluations from the numbers labs report themselves. Follow the links to check the setup before comparing scores.
- **Access** helps you find model files, hosted chat, inference APIs and GPU deployments. Check the exact checkpoint and license before using it.

## Contributing

See the [contribution guide](CONTRIBUTING.md). The model data lives in [data/](data/) as CSV files. You can also [download the JSON](https://robertboy18.github.io/open-models/data.json).

Run `python3 build.py` to build the site in `dist/`. Run `python3 refresh.py` to update Hugging Face downloads and dates.

I used AI to help build this site. Corrections and PRs are very welcome!
