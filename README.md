# Research Assistant Benchmark

Can a research assistant find the original paper and cite evidence that supports its answer? This pilot contains [10 questions about object tracking and occlusion](questions.csv).

## Try the questions

Give the assistant one question at a time in a fresh session with search enabled. Ask for a short answer, a DOI or stable paper link, and the section, figure, or table that supports the answer.

Record the question ID, model version, search tools, and cost per question. Check paper retrieval and citation support separately. An assistant can find the right paper and still misinterpret its findings.

## Results

Qwen3.5 9B found the right paper for 1 of 10 questions, and its citation supported its answer for 0 of 10. Every row is in [results.csv](results.csv).

- **Made-up citations:** for OT03 and OT10 it gave DOIs that are not registered to any paper.
- **Right paper, wrong reading:** for OT07 it found the paper but described the experiment in a way the abstract does not support.

This was one run on December 30, 2026, using a 4-bit copy of the model on a local computer with thinking off. It could make up to six tool calls per question with OpenAlex search and PubMed Central full text. The right paper appeared in its search results only once, so search was the main obstacle. Cost counts API fees only.

## Scope

The public pilot contains the questions and model results. The reference answers are held separately.
