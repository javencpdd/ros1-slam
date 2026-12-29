"""Export a self-contained read-only timeline from one domain's actual recording."""
import argparse
import json
from pathlib import Path

from nav_observation.projector import replay


def render(source):
    with source.open() as stream:
        events = list(map(json.loads, stream))
    frames = list(replay(events))
    if not frames or frames[0]['seq'] != 1 or any(
            frame['seq'] != i for i, frame in enumerate(frames, 1)):
        raise ValueError('complete recording required')
    data = json.dumps(frames, ensure_ascii=False, allow_nan=False).replace('<', '\\u003c')
    template = Path(__file__).resolve().parents[3]/'navigation/platform/nav_observation/views/timeline.html'
    return template.read_text().replace('/*FRAMES*/[]', data)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source', type=Path)
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    page = render(args.source)
    with args.output.open('x') as out:
        out.write(page)
