"""Copy historical field surveys and digest-matched drafts without rebinding."""
import argparse
import json
from pathlib import Path
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from targets.lite3.operations.patrol import Survey, checked_library, check, write_new


def migrate(archive, destination):
    archive = checked_library(archive)
    destination = checked_library(destination)
    check(not destination.exists() and archive not in destination.parents, '请指定独立的空白目标')
    sites = checked_library(archive / 'sites')
    drafts = checked_library(archive / 'patrols')
    check(sites.is_dir(), '没有旧版现场图目录')
    destination.parent.mkdir(parents=True, exist_ok=True)
    report = {'sites': [], 'patrols': [], 'excluded': []}
    with tempfile.TemporaryDirectory(dir=destination.parent) as directory:
        stage = Path(directory)
        surveys = {}
        for folder, pattern in [(sites, '*.site.json'), (drafts, '*.patrol.json')]:
            target = stage / folder.name
            target.mkdir()
            for path in sorted(folder.glob(pattern)):
                try:
                    check(path.is_file() and not path.is_symlink(), '需要独立的档案')
                    raw = path.read_bytes()
                    copy = target / path.name
                    if folder == sites:
                        copy.write_bytes(raw)
                        survey = Survey(copy)
                        surveys[survey.digest] = survey
                    else:
                        task = json.loads(raw)
                        survey = surveys.get(task['site_sha256'])
                        check(survey is not None, '原现场图摘要不匹配')
                        survey.validate_draft(task)
                        copy.write_bytes(raw)
                    report[folder.name].append(path.name)
                except (KeyError, TypeError, ValueError, AttributeError, OverflowError) as error:
                    if (target / path.name).is_file():
                        (target / path.name).unlink()
                    report['excluded'].append([path.name, str(error)])
        check(surveys, '没有可核验的历史现场图')
        write_new(stage / 'import.json', report)
        check(not destination.exists() and not destination.is_symlink(), '目标已存在')
        stage.rename(destination)
    return report


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('archive', type=Path)
    parser.add_argument('destination', type=Path)
    args = parser.parse_args()
    print(json.dumps(migrate(args.archive, args.destination), ensure_ascii=False, indent=2))
