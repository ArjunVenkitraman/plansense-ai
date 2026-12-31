# AI tests

These will measure how well PlanSense AI reads real requirements documents. The measures and scripts arrive with the AI pipeline.

## Sample documents

The documents come from [PURE](https://zenodo.org/records/1414117), a public set of 79 requirements documents.

```bash
python3 evals/download_pure.py
```

The files go to `evals/data/`, which Git ignores.

**Credit:** Ferrari, A., Spagnolo, G. O., and Gnesi, S. (2017). *PURE: a Dataset of Public Requirements Documents.* IEEE 25th International Requirements Engineering Conference. Licensed under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).
