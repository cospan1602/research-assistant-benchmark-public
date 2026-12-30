# Research Assistant Benchmark

Can a research assistant find the original paper and cite evidence that supports its answer? This pilot contains [10 questions about object tracking and occlusion](questions.csv).

## Try the questions

Give the assistant one question at a time in a fresh session with search enabled. Ask for a short answer, a DOI or stable paper link, and the section, figure, or table that supports the answer.

Record the question ID, model version, search tools, and cost per question. Check paper retrieval and citation support separately. An assistant can find the right paper and still misinterpret its findings.

## Results

Same model, same questions, one change: the search tool.

![Scores for OpenAlex and Exa on the 10 questions](results.png)

| | OpenAlex | Exa |
|---|---|---|
| Right paper in search results | 1/10 | 9/10 |
| Right paper cited | 1/10 | 6/10 |
| Citation supports the answer | 0/10 | 3/10 |
| Search cost for all 10 | $0.00 | $0.07 |

Better search fixed most of the finding, but not the reading. Even with Exa, the model cited a different paper for three of the nine questions where the right one was in its results. For OT07 it found the right paper both times and misdescribed the experiment both times.

Every row is in [results.csv](results.csv), and [plot_results.py](plot_results.py) draws the figure.

**Setup:** Qwen3.5 9B (4-bit, thinking off) on a local computer, one run per search tool on December 30, 2026, with up to six tool calls per question. Exa was limited to research papers, with GitHub excluded so it could not find this repository. Exa returns web pages, so DOIs were looked up from the links.

**Marking:** the right paper means the exact reference DOI, so conference versions of the same study (OT02 and OT04 with Exa) do not count. A citation supports an answer only if the cited section backs every part of it.

**Limits:** ten questions and one run per tool make this a small pilot. Costs are API fees only. OpenAlex stayed within its free daily allowance.

## Scope

The public pilot contains the questions and model results. The reference answers are held separately.
