"""Ask a local model the benchmark questions, with paper search as a tool.

Needs Python 3.10+ and a running Ollama server. No other packages.

    ollama pull qwen3.5:9b
    python run_benchmark.py --model qwen3.5:9b --search openalex --out answers.jsonl

Exa search also needs an API key in the EXA_API_KEY environment variable.
Answers are saved one per line, and questions already in the file are skipped.
Marking is done by hand against the reference answers.
"""

import argparse
import csv
import html
import json
import os
import re
import time
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path

OLLAMA = os.environ.get("OLLAMA_URL", "http://127.0.0.1:11434")
EUROPE_PMC = "https://www.ebi.ac.uk/europepmc/webservices/rest/search?"
NCBI = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/efetch.fcgi?db=pmc&retmode=xml&id="
OPENALEX = "https://api.openalex.org/works"
AGENT = {"User-Agent": "literature-search/1.0"}

MAX_CALLS = 6
RESULTS_PER_SEARCH = 6
ABSTRACT_CHARS = 450

PROMPT = """{question}

Use the search tools to find the original paper. Then reply with exactly these three lines:
Answer: a short answer to the question
DOI: the DOI of the paper
Section: the section, figure, or table that supports the answer"""
LAST_CALL = "No more searches. Give your final three lines now."


def fetch(url):
    for attempt in range(3):
        try:
            request = urllib.request.Request(url, headers=AGENT)
            return urllib.request.urlopen(request, timeout=40).read()
        except Exception as e:
            error = e
            time.sleep(3)
    raise error


def clean(text):
    text = html.unescape(re.sub(r"<[^>]+>", " ", text or ""))
    return re.sub(r"\s+", " ", text).strip()


def format_result(title, authors, year, journal, doi, abstract):
    return (f"title: {title}\nauthors: {authors}\nyear: {year}\njournal: {journal}\n"
            f"doi: {doi}\nabstract: {abstract[:ABSTRACT_CHARS] or 'not available'}")


def join_results(results):
    return "\n\n".join(results) or "No results. Try fewer or different words."


# OpenAlex

def openalex_abstract(work):
    """OpenAlex stores abstracts as {word: [positions]}."""
    index = work.get("abstract_inverted_index") or {}
    return clean(" ".join(w for _, w in sorted((i, w) for w, places in index.items() for i in places)))


def search_openalex(query):
    params = {
        "search": query,
        "per-page": RESULTS_PER_SEARCH,
        "select": "title,doi,publication_year,authorships,primary_location,abstract_inverted_index",
    }
    results = []
    for work in json.loads(fetch(f"{OPENALEX}?{urllib.parse.urlencode(params)}"))["results"]:
        source = (work.get("primary_location") or {}).get("source") or {}
        results.append(format_result(
            clean(work["title"]),
            ", ".join(a["author"]["display_name"] for a in work["authorships"][:3]),
            work["publication_year"],
            source.get("display_name"),
            (work["doi"] or "").replace("https://doi.org/", ""),
            openalex_abstract(work),
        ))
    return join_results(results), 0.0


# Exa

def europe_pmc(query):
    params = {"query": query, "format": "json", "resultType": "core"}
    return json.loads(fetch(EUROPE_PMC + urllib.parse.urlencode(params)))["resultList"]["result"]


def find_doi(url, text):
    """Exa returns web pages, so work out the DOI from the link, then from the text."""
    url = urllib.parse.unquote(url)
    if m := re.search(r'10\.\d{4,9}/[^\s?#&"<>]+', url):
        return re.sub(r"(/(full|pdf|abstract|epdf|meta|fulltext)|\.pdf|v\d+(\.full.*)?)+$", "", m.group())
    if m := re.search(r"PMC\d+", url):
        return next(iter(europe_pmc(f"PMCID:{m.group()}")), {}).get("doi")
    if m := re.search(r"pubmed[^/]*/(?:pubmed/)?(\d+)", url):
        return next(iter(europe_pmc(f"EXT_ID:{m.group(1)} AND SRC:MED")), {}).get("doi")
    if m := re.search(r"nature\.com/articles/([\w.-]+)", url):
        return "10.1038/" + m.group(1)
    if m := re.search(r"arxiv\.org/\w+/(\d+\.\d+)", url):
        return "10.48550/arXiv." + m.group(1)
    m = re.search(r'(?:doi\.org/|doi:\s*)(10\.\d{4,9}/[^\s"<>,;)\]]+)', text or "", re.I)
    return m.group(1).rstrip(".") if m else None


def exa_request(query):
    body = {
        "query": query,
        "type": "auto",
        "category": "research paper",
        "numResults": RESULTS_PER_SEARCH,
        # This repository is on GitHub, so keep the model from finding it.
        "excludeDomains": ["github.com", "githubusercontent.com"],
        "contents": {"text": {"maxCharacters": 3000}},
    }
    headers = {"x-api-key": os.environ["EXA_API_KEY"], "Content-Type": "application/json", **AGENT}
    for attempt in range(3):
        try:
            request = urllib.request.Request("https://api.exa.ai/search", json.dumps(body).encode(), headers)
            return json.load(urllib.request.urlopen(request, timeout=60))
        except urllib.error.HTTPError as e:
            error = RuntimeError(f"{e.code} {e.read()[:300]}")
            if e.code < 500 and e.code != 429:
                break
        except Exception as e:
            error = e
        time.sleep(3)
    raise error


def search_exa(query):
    response = exa_request(query)
    results = []
    for page in response["results"]:
        try:
            doi = find_doi(page["url"], page.get("text"))
        except Exception:
            doi = None
        text = clean(page.get("text"))
        if m := re.search(r"\babstract\b[:. ]*", text[:2500], re.I):
            text = text[m.end():]
        results.append(format_result(
            clean(page.get("title")),
            (page.get("author") or "not given")[:80],
            (page.get("publishedDate") or "")[:4] or "not given",
            urllib.parse.urlparse(page["url"]).netloc,
            doi or "not given",
            text,
        ))
    return join_results(results), (response.get("costDollars") or {}).get("total", 0)


# Reading a paper

def paragraphs(section, path=()):
    """Yield (section path, text) for every paragraph, figure and table."""
    for child in section:
        if child.tag == "sec":
            title = child.find("title")
            name = clean("".join(title.itertext())) if title is not None else ""
            yield from paragraphs(child, (*path, name))
        elif child.tag in ("p", "fig", "table-wrap"):
            yield " > ".join(path), clean(" ".join(child.itertext()))


def read_paper(doi, look_for):
    """Return the four passages sharing the most words with look_for, or the abstract."""
    doi = re.sub(r"^(https?://(dx\.)?doi\.org/|doi:)", "", doi.strip(), flags=re.I)
    records = europe_pmc(f'DOI:"{doi}"')
    pmcid = next((r["pmcid"] for r in records if r.get("pmcid")), None)
    passages = []
    if pmcid:
        body = ET.fromstring(fetch(NCBI + pmcid[3:])).find(".//body")
        if body is not None:
            passages = list(paragraphs(body))
    if passages:
        def words(text):
            return set(re.findall(r"[a-z0-9]{3,}", text.lower()))

        wanted = words(look_for)
        ranked = sorted(range(len(passages)), key=lambda i: -len(wanted & words(passages[i][1])))
        sections = "; ".join(dict.fromkeys(name for name, _ in passages))
        best = [f"[{passages[i][0]}] {passages[i][1][:900]}" for i in sorted(ranked[:4])]
        return f"Sections: {sections[:500]}\n\n" + "\n\n".join(best)

    abstract = next((clean(r["abstractText"]) for r in records if r.get("abstractText")), "")
    if not abstract:
        url = f"{OPENALEX}/doi:{urllib.parse.quote(doi)}?select=abstract_inverted_index"
        abstract = openalex_abstract(json.loads(fetch(url)))
    return "Full text is not available. Abstract only:\n" + (abstract or "not available")


# Model

def tool(name, description, **parameters):
    properties = {k: {"type": "string", "description": v} for k, v in parameters.items()}
    schema = {"type": "object", "properties": properties, "required": list(parameters)}
    return {"type": "function",
            "function": {"name": name, "description": description, "parameters": schema}}


SEARCHES = {"openalex": ("OpenAlex", search_openalex), "exa": ("Exa", search_exa)}


def make_tools(search):
    return [
        tool("search_papers", f"Search {SEARCHES[search][0]} for papers.", query="keywords"),
        tool("read_paper", "Show the passages of a paper that best match what you are looking for.",
             doi="DOI from the search results", look_for="keywords for the passage"),
    ]


def chat(model, messages, tools):
    body = {
        "model": model,
        "messages": messages,
        "stream": False,
        "think": False,
        "options": {"num_ctx": 16384, "temperature": 0, "seed": 1, "num_predict": 400},
    }
    if tools:
        body["tools"] = tools
    request = urllib.request.Request(f"{OLLAMA}/api/chat", json.dumps(body).encode())
    return json.load(urllib.request.urlopen(request, timeout=1500))["message"]


def ask(model, search, question):
    tools = make_tools(search)
    messages = [{"role": "user", "content": PROMPT.format(question=question)}]
    calls, cost, start = 0, 0.0, time.time()
    while True:
        message = chat(model, messages, tools if calls < MAX_CALLS else None)
        messages.append(message)
        if not message.get("tool_calls") or calls >= MAX_CALLS:
            break
        for call in message["tool_calls"]:
            name, args = call["function"]["name"], call["function"]["arguments"]
            calls += 1
            try:
                if name == "search_papers":
                    result, price = SEARCHES[search][1](args["query"])
                    cost += price
                else:
                    result = read_paper(args["doi"], args["look_for"])
            except Exception as e:
                result = f"Error: {type(e).__name__}: {e}"
            messages.append({"role": "tool", "tool_name": name, "content": result})
        if calls >= MAX_CALLS:
            messages.append({"role": "user", "content": LAST_CALL})
    return {"answer": message.get("content", ""), "tool_calls": calls, "cost_usd": round(cost, 4),
            "seconds": round(time.time() - start), "messages": messages}


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--model", required=True, help="Ollama model name")
    parser.add_argument("--search", required=True, choices=SEARCHES)
    parser.add_argument("--questions", type=Path, default="questions.csv")
    parser.add_argument("--out", type=Path, required=True, help="JSONL file for the answers")
    args = parser.parse_args()
    if args.search == "exa" and not os.environ.get("EXA_API_KEY"):
        parser.error("set EXA_API_KEY to use Exa")

    done = set()
    if args.out.exists():
        done = {json.loads(line)["id"] for line in args.out.read_text().splitlines()}
    with open(args.questions, newline="") as f:
        questions = [row for row in csv.DictReader(f) if row["id"] not in done]
    for row in questions:
        result = ask(args.model, args.search, row["question"])
        with open(args.out, "a") as f:
            f.write(json.dumps({"id": row["id"], "model": args.model, "search": args.search, **result}) + "\n")
        print(f"{row['id']}  {result['tool_calls']} calls  {result['seconds']}s\n{result['answer']}\n", flush=True)


if __name__ == "__main__":
    main()
