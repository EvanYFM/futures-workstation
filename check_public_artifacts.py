"""Validate a built/public workstation before publishing; does not mutate data."""
import argparse,json,pathlib,re,subprocess

def validate(root, previous=None):
    root=pathlib.Path(root)
    for p in root.rglob('*'):
        if '.git' in p.parts or not p.is_file():continue
        rel=p.relative_to(root).as_posix()
        if p.is_symlink():raise ValueError('Symbolic link: '+rel)
        if 'imported' in p.parts or p.name in {'journal.json','user_journal.json'} or p.name.startswith('.env'):
            raise ValueError('Private artifact: '+rel)
        if p.suffix in {'.js','.json','.html','.txt','.md','.yml'}:
            if re.search(r'github_pat_[A-Za-z0-9_]{30,}|gh[pousr]_[A-Za-z0-9]{30,}|-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----',p.read_text(encoding='utf-8')):
                raise ValueError('Credential pattern: '+rel)
    def read(p):return json.loads((root/p).read_text(encoding='utf-8'))
    meta=read('data/dashboard-meta.json');manifest=read('run-manifest.json')
    dates=sorted(p.stem for p in (root/'data/snapshots').glob('*.json') if re.fullmatch(r'\d{8}',p.stem))
    if not dates or sorted(meta['dates']) != dates:
        raise AssertionError('meta must include every retained snapshot')
    if not (meta['latestDate'] == manifest['latestDate'] == dates[-1]):
        raise AssertionError('latestDate does not match the newest snapshot')
    if manifest['snapshotDates'] != meta['dates'] or manifest['snapshotCount'] != len(dates):
        raise AssertionError('manifest snapshot list or count mismatch')
    for d in dates:
        base = root / 'data/snapshots' / f'{d}.json'
        if json.loads(base.read_text(encoding='utf-8'))['date'] != d:
            raise AssertionError('snapshot date mismatch: ' + d)
    # Backtests run before the current snapshot is built. One session of lag is valid.
    if not (root / 'data/backtest.json').is_file():
        raise AssertionError('backtest.json missing from public artifacts')
    span = ((read('data/backtest.json').get('windows') or {}).get('full') or {}).get('span') or {}
    to = span.get('to')
    if not to:
        raise AssertionError('backtest.json missing windows.full.span.to')
    if to not in dates:
        raise AssertionError(f'backtest.json span.to {to} is not a retained snapshot date')
    if to not in dates[-2:]:
        raise AssertionError(f'backtest.json stale: span.to {to} trails {dates[-1]} by '
                             f'{len(dates)-1-dates.index(to)} trading days; run `make backtest REPORT_DATE={dates[-1]}` before publishing')
    if previous and not set(previous['dates']) <= set(dates):
        raise AssertionError('existing history would be removed')
    print('Public artifacts verified:',len(dates),'dates, latest',max(dates))

if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('root');parser.add_argument('--previous-meta');a=parser.parse_args()
    validate(a.root,json.loads(pathlib.Path(a.previous_meta).read_text(encoding='utf-8')) if a.previous_meta else None)
