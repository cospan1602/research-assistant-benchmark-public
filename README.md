# Research Assistant Benchmark

Can a research assistant find the original paper and cite evidence that supports its answer? This pilot contains [10 questions about object tracking and occlusion](questions.csv).

## Try the questions

Give the assistant one question at a time in a fresh session with search enabled. Ask for a short answer, a DOI or stable paper link, and the section, figure, or table that supports the answer.

Record the question ID, model version, search tools, and cost per question. Check paper retrieval and citation support separately. An assistant can find the right paper and still misinterpret its findings.

## Results

Each step changes one thing: first the search tool, then the model.

![Scores for the three runs on the 10 questions](results.png)

| | Qwen3.5 9B + OpenAlex | Qwen3.5 9B + Exa | Gemma 4 E4B + Exa |
|---|---|---|---|
| Right paper in search results | 1/10 | 9/10 | 8/10 |
| Right paper cited | 1/10 | 6/10 | 6/10 |
| Citation supports the answer | 0/10 | 3/10 | 5/10 |
| Search cost for all 10 | $0.00 | $0.07 | $0.07 |

Changing the search tool made the largest difference. Changing the model did not find more papers, and the gap between 3 and 5 supported citations is too small to separate the two models.

A supported citation can still miss the question. Two of Gemma's five (OT02 and OT07) describe the cited paper accurately but do not answer what was asked.

Every row is in [results.csv](results.csv), and [plot_results.py](plot_results.py) draws the figure.

**Setup:** Both models ran on a local computer (4-bit, thinking off), one run per setup on December 30, 2026, with up to six tool calls per question. Exa was limited to research papers, with GitHub excluded so it could not find this repository. Exa returns web pages, so DOIs were looked up from the links.

**Marking:** The right paper means the exact reference DOI, so conference versions of the same study (such as OT02 and OT04 for Qwen with Exa) do not count. A citation supports an answer only if the cited section backs every part of it.

**Limits:** Ten questions and one run per setup make this a small pilot. Costs are API fees only. OpenAlex stayed within its free daily allowance.

## Run it

[run_benchmark.py](run_benchmark.py) needs Python 3.10+ and [Ollama](https://ollama.com), with no other packages. Exa search also needs a key in `EXA_API_KEY`.

```
ollama pull qwen3.5:9b
python run_benchmark.py --model qwen3.5:9b --search openalex --out answers.jsonl
```

It saves each answer with the full search transcript. Marking is done by hand.

## Scope

The public pilot contains the questions, model results and run script. The reference answers are held separately.
