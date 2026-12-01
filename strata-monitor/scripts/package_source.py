"""Package the editable application without hosting identity or nested archives."""
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED

root = Path(__file__).resolve().parents[1]
archive = root / 'dist' / 'strata-monitor.zip'
files = [root / 'README.md', root / 'SAS_DETAIL.md', root / 'examples/gl_monitoring_cells.sas7bdat']
for folder in ('dist', 'scripts', 'tests'):
    files.extend(p for p in (root / folder).rglob('*')
                 if p.is_file() and p.suffix in {'.html','.css','.mjs','.svg','.json','.py'})
with ZipFile(archive, 'w', compression=ZIP_DEFLATED) as bundle:
    for path in sorted(files):
        bundle.write(path, str(Path('strata-monitor') / path.relative_to(root)))
print(archive.name)
