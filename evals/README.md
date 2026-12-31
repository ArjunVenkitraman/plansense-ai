# AI tests

These will measure how well PlanSense AI reads real requirements documents. The measures and scripts arrive with the AI pipeline.

## Sample documents

The documents come from [PURE](https://zenodo.org/records/1414117), a public set of 79 requirements documents.

```bash
python3 evals/download_pure.py
```

The files go to `evals/data/`, which Git ignores.

### The 10 we use

All ten are in `evals/data/pure/req/`. They describe business or everyday software, because that is what PlanSense AI plans. Each one writes its requirements differently, so the AI cannot do well by learning one style.

| File | Pages | What it describes | Why it is useful |
|---|---|---|---|
| **Label these first** | | | |
| `2007 - e-store.doc` | 15 | Online shop | Short "The system shall" sentences. The only Word file |
| `2010 - home 1.3.pdf` | 15 | Smart home system | Numbered requirements, up to four levels deep |
| `2009 - library.pdf` | 18 | Library system | Every requirement is a small card with an ID and a priority |
| **Label these later** | | | |
| `2009 - video search.pdf` | 14 | Video search tool | User actions first, then a REQ list |
| `2005 - microcare.pdf` | 33 | Health voucher system | Long text that rarely says "shall", so the AI must understand it |
| `2008 - vub.pdf` | 40 | Publications website | Includes limits and future ideas that must not become tasks |
| `2007 - water use.pdf` | 42 | Water use tracking | Requirements in tables, linked to use cases |
| **Keep untouched** | | | |
| `2008 - keepass.pdf` | 29 | Password manager | Step-by-step user flows with a REQ list |
| `2001 - ctc network.pdf` | 32 | Traffic centre network | IDs and long lists inside tables |
| `2006 - stewards.pdf` | 45 | Farm research data website | Long, mixed text with many definitions |

**Keep the last three untouched.** Do not look at their results while improving the prompts. They show whether the AI works on documents it was not tuned for, so report their scores separately.

**Left out on purpose:** files marked confidential or proprietary by their owners, such as `2009 - inventory 2.0.pdf`, and files about games, hardware or space missions.

PlanSense AI reads `.docx`, not the older `.doc`, so convert the shop file once with [LibreOffice](https://www.libreoffice.org/):

```bash
cd evals/data/pure/req
soffice --headless --convert-to docx "2007 - e-store.doc"
```

**Credit:** Ferrari, A., Spagnolo, G. O., and Gnesi, S. (2017). *PURE: a Dataset of Public Requirements Documents.* IEEE 25th International Requirements Engineering Conference. Licensed under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).
