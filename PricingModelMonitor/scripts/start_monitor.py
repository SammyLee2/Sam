"""Validate inputs relative to this installation and open the published offline page."""
import argparse
from contextlib import contextmanager
from datetime import datetime, timezone
import html
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import webbrowser

ROOT = Path(__file__).resolve().parents[1]
STATE = ROOT / "state"
PUBLIC = ROOT / "dist" / "data"


def read(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def local_input(name):
    if not isinstance(name, str) or Path(name).is_absolute():
        raise ValueError(f"프로그램 폴더 기준 상대경로가 필요합니다: {name!r}")
    result = (ROOT / name).resolve()
    if ROOT not in result.parents or not result.is_file():
        raise ValueError(f"입력 파일을 확인하세요: {name}")
    return result


def atomic_bytes(path, contents):
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as tmp:
        name = Path(tmp.name)
        tmp.write(contents)
    try:
        os.replace(name, path)
    finally:
        name.unlink(missing_ok=True)


@contextmanager
def refresh_lock():
    STATE.mkdir(exist_ok=True)
    with (STATE / 'refresh.lock').open('a+b') as f:
        if f.tell() == 0:
            f.write(b'0')
            f.flush()
        f.seek(0)
        try:
            if os.name == 'nt':
                import msvcrt
                msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl
                fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError as exc:
            raise ValueError("다른 갱신이 진행 중입니다. 완료 후 다시 실행하세요.") from exc
        yield


def invoke(script, *args):
    result = subprocess.run([sys.executable, '-X', 'utf8', str(script), *map(str, args)],
                            stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    message = result.stdout.decode('utf-8', errors='replace').strip()
    if result.returncode:
        raise ValueError(message)
    print(message, flush=True)


def update(config_path, node, context):
    cfg = read(config_path)
    for k in ('registry', 'cells', 'controls'):
        context[k] = cfg[k]
    registry, raw, ctrl = (local_input(cfg[k]) for k in ('registry', 'cells', 'controls'))
    context['snapshotId'] = read(registry)['snapshotId']
    archive = STATE / 'archive'
    invoke(ROOT/'sas/stage_refresh.py', '--site', ROOT, '--dataset', raw, '--controls', ctrl,
           '--registry', registry, '--archive', archive, '--node', node, '--mapping', config_path,
           '--encoding', cfg.get('encoding', 'utf-8'))
    snapshot = context['snapshotId']
    staged = archive / snapshot
    manifest = read(staged/'registry.json')
    if manifest['snapshotId'] != snapshot:
        raise ValueError("스테이징 릴리스 ID가 입력과 다릅니다.")
    pages = STATE / 'pages'
    pages.mkdir(exist_ok=True)
    page = pages / (snapshot + '.html')
    # Prepare every file before committing the single registry pointer.
    with tempfile.TemporaryDirectory(dir=STATE) as temp:
        rendered = Path(temp) / 'Monitor.html'
        invoke(ROOT/'scripts/package_offline.py', rendered, '--data', staged)
        atomic_bytes(page, rendered.read_bytes())
    for k in ('factFile','pairedFile'):
        file = manifest[k]
        atomic_bytes(PUBLIC/file, (staged/file).read_bytes())
    # A failed activation of a new ID cannot change the current page's stamp.
    # A same-ID retry leaves an identical registry in place and commits its stamp last.
    pointer = PUBLIC/'registry.json'
    proposed = (staged/'registry.json').read_bytes()
    swap = not pointer.exists() or pointer.read_bytes() != proposed
    stamp = {'snapshotId': snapshot, 'lastSuccessfulAt': datetime.now(timezone.utc).isoformat(timespec='seconds')}
    atomic_bytes(page.with_suffix('.refresh.js'), ('globalThis.monitorPublished = '+json.dumps(stamp)+';').encode('utf-8'))
    if swap:
        atomic_bytes(pointer, proposed)
    return page


def show(path):
    if os.name == 'nt':
        os.startfile(path)
    else:
        webbrowser.open(path.as_uri())


def main(args):
    context = {'config': args.config}
    node = args.node or str(ROOT/'runtime/node/node.exe')
    try:
        with refresh_lock():
            page = update(local_input(args.config), node, context)
        print(f"갱신 완료 | {context['snapshotId']}\n{page}", flush=True)
    except Exception as exc:
        message = '\n'.join(f'{k}: {v}' for k,v in context.items())+'\n\n'+str(exc)
        print("갱신 실패\n"+message, file=sys.stderr, flush=True)
        STATE.mkdir(exist_ok=True)
        atomic_bytes(STATE/'last-error.txt', message.encode('utf-8'))
        prev = ''
        pointer = PUBLIC/'registry.json'
        if pointer.is_file():
            prior = read(pointer)['snapshotId']
            from urllib.parse import quote
            if (STATE/'pages'/(prior+'.html')).is_file():
                stem = "pages/" + quote(prior, safe="")
                prev = (f'<p><a href="{stem}.html?retained=1">직전 정상 화면 열기 · {html.escape(prior)}</a></p>'
                        f'<p>마지막 성공 시각 · <time id="last-success" data-snapshot="{html.escape(prior, quote=True)}">기록 없음</time></p>'
                        f'<script src="{stem}.refresh.js"></script><script>'
                        'const el=document.getElementById("last-success"), s=globalThis.monitorPublished;'
                        'if(s && s.snapshotId===el.dataset.snapshot){const d=new Date(s.lastSuccessfulAt);'
                        'if(Number.isFinite(d.getTime()))el.textContent=d.toISOString().slice(0,19).replace("T"," ")+" UTC";}'
                        '</script>')
        page = STATE/'refresh-failed.html'
        content = ('<!doctype html><meta charset="utf-8"><html lang="ko"><title>갱신 실패</title>'
                   '<main style="max-width:65em;margin:3em auto;font:16px system-ui"><h1>데이터 갱신 실패</h1>'
                   +prev+'<p>입력과 오류 원인을 확인한 후 Start_Monitor.cmd를 다시 실행하세요.</p>'
                   '<pre style="white-space:pre-wrap">'+html.escape(message)+'</pre></main></html>')
        atomic_bytes(page, content.encode('utf-8'))
        if not args.no_open:
            show(page)
        return 1
    if not args.no_open:
        show(page)
    return 0


if __name__ == '__main__':
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--config', default='config/monitor.json')
    cli.add_argument('--no-open', action='store_true')
    cli.add_argument('--node', help='Alternate local Node executable for portability testing')
    sys.exit(main(cli.parse_args()))
