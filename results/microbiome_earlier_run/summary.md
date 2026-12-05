# Microbiome 5-class results (250-profile stratified sample, zero-shot)

50 profiles per class, sampled across studies from 16,802. Chance = 20%. Unparsed = no final answer (mostly hit the 12,000-token limit); counted as wrong.

| Model | Overall acc | Balanced acc | Macro-F1 | healthy_control | crohns_disease | ulcerative_colitis | colorectal_cancer | type_2_diabetes | Unparsed |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| kimi-k3.1-pro | 27.6% | 27.6% | 0.226 | 82% | 26% | 2% | 22% | 6% | 7/250 |
| deepseek-v4.1-flash | 23.2% | 23.2% | 0.202 | 18% | 46% | 0% | 36% | 16% | 1/250 |
| glm-5.3-flash | 18.4% | 18.4% | 0.196 | 36% | 24% | 4% | 12% | 16% | 56/250 |
| qwen3.8-2.4t | 12.8% | 12.8% | 0.080 | 58% | 0% | 0% | 6% | 0% | 81/250 |
