# Microbiome (curatedMetagenomicData)

16,802 stool microbiome profiles from 76 studies. The model sees `prompt.md` followed by one
profile (MetaPhlAn species and relative abundances) and returns exactly one class name:

| Class | Profiles | Studies |
|---|---:|---:|
| `healthy_control` | 13,261 | 75 |
| `crohns_disease` | 1,168 | 6 |
| `ulcerative_colitis` | 860 | 5 |
| `colorectal_cancer` | 625 | 11 |
| `type_2_diabetes` | 888 | 7 |

## Files

- `prompt.md`: the prompt.
- `profiles.jsonl.gz`: one profile per line, with only a `profile_id` and the abundances.
  Gzipped because the plain file (174 MB) is over GitHub's 100 MB limit.
- `answer_key.tsv`: label, study, subject, sample and fold per profile. Never sent to the model.

Source: processed MetaPhlAn species abundances from
[curatedMetagenomicData](https://waldronlab.io/curatedMetagenomicData/articles/curatedMetagenomicData.html),
stool samples only.

## Limits

Labels are curated diagnoses. Study, geography and sequencing effects may drive apparent
performance, and some classes come from few studies. This is not a clinical diagnostic.
