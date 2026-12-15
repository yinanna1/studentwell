"""Render the same vocabulary into the live and offline StudentWell pages."""
import csv
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]


def render_page(directory):
    vocabulary = json.loads((ROOT / 'ontology/mental-health-vocabulary.json').read_text())
    survey = json.loads((ROOT / 'ontology/survey-concern-vocabulary.json').read_text())
    template = (HERE / 'index.html').read_text()
    for marker, data in [('__DIRECTORY__', directory), ('__MENTAL_HEALTH_VOCABULARY__', vocabulary),
                         ('__SURVEY_CONCERN_VOCABULARY__', survey['entries'])]:
        template = template.replace(marker, json.dumps(data, ensure_ascii=False).replace('<', r'\u003c'))
    return template


if __name__ == '__main__':
    with (HERE / 'directory.csv').open() as stream:
        rows = list(csv.DictReader(stream, skipinitialspace=True))
    if not rows:
        raise ValueError('The PuppyGraph export is empty.')
    output = ROOT / 'output/StudentWell-Final-Demo.html'
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(render_page(rows))
