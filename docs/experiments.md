# Evaluation and sentiment experiments

Run commands from the repository root.

## Evaluate search quality

After building both indexes, run these commands from the repo root. The review app runs separately from the search app.

```sh
.venv/bin/python -m src.evaluation.build
.venv/bin/python -m src.evaluation.report metadata
.venv/bin/python -m src.evaluation.web
```

Open http://127.0.0.1:8766 and grade one query at a time. Use another terminal to run `.venv/bin/python -m src.evaluation.report dev`. Reserve the test split until you freeze your ranking decisions. Run the same report with `test` once ready.

### Two sources of relevance judgments

* Metadata gives a repeatable proxy. Six manually written queries across four cities check exact, case-sensitive amenity tags and inclusive budget caps. The EV charger paraphrase shares the original target. These 24 cases are correlated. Missing or differently named tags count as negatives even when the property might have the amenity. BM25 can read the same tags. This measures catalog matching and favors literal terms.
* Human review uses eight different intents. Four are for development and four are held out by intent. The pool is the shuffled union of the three top-ten lists per query. Grade evidence in each listing independently. Zero means unrelated or contradictory, one means weak support, two means a good match with some uncertainty and three means clear support for the whole request. Skip genuinely uncertain cases and return with Resume. A missing grade is never a zero. A single reviewer can introduce bias. For stronger evidence have a second reviewer grade independently and reconcile disagreements.

### Interpret the report

Each complete query counts equally. NDCG@10 uses exponential gain and log discounts, with the ideal ordering drawn from the available judgments. Precision@10 divides hits by ten even on short lists. MRR@10 uses the first hit and gives zero if none appear. Human hits require grade 2 or 3. All-zero human pools score zero. Metadata queries with no known positives are excluded and counted as unscorable. Recall@50 uses all known positives across the city and is only reported for metadata. A ten-deep human pool cannot establish full catalog recall.

Stop the grading app before rebuilding. Under ignored data/evaluation/, current points to a frozen JSON run. The reports write per-query scores to separate JSON files. Back up labels.sqlite before moving machines. Labels are keyed by database digest, city, query, rubric and listing ID. Rebuilding on the same snapshot reuses existing judgments. Grade any newly retrieved candidates before comparing systems on a common pool. Avoid tuning against test results. These are listing relevance judgments, not evidence about bookings or causal effects.

## Local sentiment pilot

This experiment is separate from the browser ranker. It uses one sentence and one target aspect per example. The five targets are quietness, internet, cleanliness, comfort and location. Llama 3.2 acts as a provisional annotator. A small TF-IDF and logistic regression model learns from those judgments. Neither the model's own judgments nor the handwritten prompt checks establish accuracy.

Start the installed Ollama server in a separate terminal with the local llama3.2:latest model available.

```sh
OLLAMA_HOST=127.0.0.1:11439 OLLAMA_NO_CLOUD=1 ollama serve
```

From the repo root with all four review snapshots present, run the following once for a fresh sample. Before changing the sample, prompt or model, archive data/sentiment/ so old annotations and model artifacts stay together.

```sh
.venv/bin/python -m src.sentiment.sample
.venv/bin/python -m src.sentiment.check
.venv/bin/python -m src.sentiment.judge --limit 25
.venv/bin/python -m src.sentiment.judge
.venv/bin/python -m src.sentiment.train
.venv/bin/python -m src.sentiment.review
```

The judge sends only the aspect and sentence plus instructions to loopback. Inspect the pilot before resuming. The generated data directory is ignored by Git. Review text may include personal details, so keep it local. The output file silver.jsonl records the model digest and prompt version. The job resumes from saved judgments.

The sampler targets aspect terms rather than drawing a representative sample of all stays. It assigns every fifth selected sentence to a different aspect where possible to include likely unrelated pairs. These pairs still need classification. It deduplicates normalized text, partitions by listing ID and selects 250 examples per city. This favors explicit English mentions and does not estimate real-world sentiment prevalence.

Use http://127.0.0.1:8767/ to grade the 100 development examples. Use unrelated when the aspect is absent and neutral when the aspect is explicitly mentioned without a clear opinion. Human labels stay in data/sentiment/human.sqlite. Run `.venv/bin/python -m src.sentiment.score` to report per-class metrics and macro F1 after grading. Use --split test with review and score only after freezing decisions. Never use the 100 final test examples for prompt or model selection.

### Fine-tuning and comparison

After generating the 800 training judgments and training the logistic regression baseline, run the following from the repo root. The first command uses the locally cached MiniLM weights from catalog indexing. It fine-tunes a separate copy of all encoder layers and a four-class classification head. It leaves the browser model and vector index unchanged.

```sh
HF_HUB_OFFLINE=1 .venv/bin/python -m src.sentiment.finetune
.venv/bin/python -m src.sentiment.compare
```

The model reads the aspect and sentence as a pair. The pilot uses four epochs, batch size 32, 64 tokens, AdamW with learning rate 0.00004 and inverse square root class weighting. The default comparison requires complete human development labels. The optional --source ai reads a separate local ai-dev.jsonl containing id and label, and is restricted to development. It measures agreement with another AI reviewer. Use --split test with human labels only after freezing model decisions.

The four-class comparison covers all five topics. The separate comparison with live rules only covers quietness and internet. Neutral and unrelated map to no signal there. Compare complaints detected and warnings issued before changing production ranking. This sentence-level diagnostic does not measure search relevance.
