# StudentWell

StudentWell is a course project that helps students find campus support in their own words. Try “I’m struggling to organize my course paper.” The app can retrieve Writing Center consultations and explain the match, show eligibility information, and link to the official service page. Broad requests prompt clarification. Requests beyond the directory get a no-match message.

## Architecture

- **Neo4j and Cypher** analyze survey responses and reported use of support services.
- **Protégé, RDF, OWL and SKOS** model a controlled vocabulary and source-backed mappings. SHACL checks the mapping structure, and SPARQL retrieves evidence from the semantic model.
- **Python and PuppyGraph** match a request to a controlled concern and retrieve a service from a PostgreSQL directory. A local Qwen model can draft an optional introductory sentence. The service card gets its evidence directly from the directory.

## Run the demo locally

**Offline preview** requires Python 3. Run `python3 presentation-demo/final/render_page.py` from the repository root, then open `output/StudentWell-Final-Demo.html`. This uses the bundled service catalog snapshot.

**Live lookup** requires Python 3 and Docker Compose. Run the commands below from the repository root. Keep the two locally generated passwords in this shell session. Use the PuppyGraph password when signing in to its local UI.

```sh
export STUDENTWELL_GRAPH_PASSWORD="$(python3 -c 'import secrets; print(secrets.token_hex(24))')"
export STUDENTWELL_POSTGRES_PASSWORD="$(python3 -c 'import secrets; print(secrets.token_hex(24))')"
python3 puppygraph/prepare.py
docker compose -f puppygraph/compose.yaml up -d
python3 -m venv .venv
.venv/bin/python -m pip install -r presentation-demo/final/requirements.txt
```

Open http://localhost:18081, sign in as `puppygraph` with your local graph password, and load the generated `puppygraph/schema.json` in the Graph tab. That generated file contains the local PostgreSQL password. Keep it on your machine. Run `.venv/bin/python presentation-demo/final/server.py` and open http://127.0.0.1:18780. The app can display graph evidence without the language model or any API key.

For optional local reply generation, download the [Qwen2.5 0.5B Instruct Q4_K_M GGUF](https://huggingface.co/Qwen/Qwen2.5-0.5B-Instruct-GGUF) to `build/final-defense/model/qwen2.5-0.5b-instruct-q4_k_m.gguf` and run `docker compose -f presentation-demo/final/model.compose.yaml up -d`.

## Reproduce the survey analysis

Download the spring 2022 CSV and scale documentation workbook from the [University of Helsinki dataset](https://zenodo.org/records/19492338). Put them in `data/external/helsinki/` as `2022_5_spring.csv` and `scale-documentation.xlsx`. The importer checks both files against the bundled documentation.

From `neo4j/`, run `python3 studentwell.py init`, `docker compose up -d`, `python3 studentwell.py wait`, `python3 studentwell.py load`, then `python3 import_survey.py`. Open Neo4j Browser at http://localhost:17474/browser and run the CQ1/CQ2 queries in `presentation-demo/academic-4to6/`.

Of 1,458 response records, 832 rated feeling overwhelmed by studies from 4 through 6. Within that group, 143 explicitly reported unmet support and 689 had missing answers for that item. CQ2 counts reported service use within the same group. One response can count toward multiple service categories.

## Neo4j competency question answers

- **CQ1, academic strain and unmet support** — [Summary query](presentation-demo/academic-4to6/CQ1-overview.cypher) and [rating distribution](presentation-demo/academic-4to6/CQ1-distribution.cypher).
- **CQ2, reported support use** — [Service-use query for the same survey group](presentation-demo/academic-4to6/CQ2-answer.cypher).
- **CQ3, academic-support directory matches** — [Directory query](presentation-demo/academic-4to6/CQ3-answer.cypher). The saved results show Peer Tutoring and a conditional Writing Center match, with the rationale, eligibility information, and source for each. This is CQ3 in the Neo4j query set. The final defense uses CQ3 for vocabulary and discusses service retrieval later.

[Saved CQ1–CQ3 answers](presentation-demo/academic-4to6/answer-results.json) contain aggregate survey counts and public directory matches.

## Evaluation and sources

The saved demo run passed 17 scripted cases. The semantic validation confirms that a mapping without its source fails validation and that the source-backed writing mapping is queryable. The prototype directory covers one institution.

- Slimmen et al. (2026), [Student mental wellbeing as an interconnected system](https://doi.org/10.1016/j.ssmph.2026.101936), motivated the project.
- Niikkonen et al. (2026), [University Student Well-being During Covid-19](https://doi.org/10.5281/zenodo.19492338), supplied the separate survey data.
- Service evidence comes from the official pages linked in the bundled directory.
