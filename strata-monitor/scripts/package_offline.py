"""Bundle the static app, its named ES modules and a snapshot into portable HTML."""
import argparse
from portfolio_catalog import folder_catalog
import base64
import json
import re
import subprocess
import sys
from pathlib import Path

root = Path(__file__).resolve().parents[1]
dist = root / "dist"
cli = argparse.ArgumentParser(description=__doc__)
cli.add_argument("output", nargs="?", type=Path, default=root / "Strata_Model_Monitor.html")
cli.add_argument("--model", help="Default model route when the file is opened without a hash")
cli.add_argument("--portfolio", type=Path, help="Main product folder containing saved monthly evaluations and History")
args = cli.parse_args()
subprocess.run([sys.executable, str(root / "scripts/package_source.py")], check=True)
manifest = json.loads((dist / "data/registry.json").read_text(encoding='utf-8'))
files = {"./mark.svg":"image/svg+xml", "./strata-monitor.zip":"application/zip",
         "./data/registry.json":"application/json", "./data/"+manifest["factFile"]:"application/json"}
if manifest.get("pairedFile"):
    files["./data/"+manifest["pairedFile"]]="application/json"
assets = {key:"data:"+mime+";base64,"+base64.b64encode((dist / key).read_bytes()).decode("ascii")
          for key,mime in files.items()}

# Preserve module scopes, including the distinct chart and routing helpers.
imports = re.compile(r"""^import\s+\{([^}]+)\}\s+from\s+['"]([^'"]+)['"];?""", re.M)
exports = re.compile(r"^export\s+(?:async\s+)?(?:function|const|let|class)\s+(\w+)", re.M)
parts, modules = [], {}


def compile_module(path, entry=False):
    path = path.resolve()
    if path in modules:
        return modules[path]
    source = path.read_text(encoding='utf-8')
    def require(match):
        ref = compile_module(path.parent / match[2])
        return "const {" + match[1] + "} = " + ref + ";"
    source = imports.sub(require, source)
    names = exports.findall(source)
    source = re.sub(r"^export\s+", "", source, flags=re.M)
    ref = "module" + str(len(modules))
    modules[path] = ref
    if entry:
        source = source.replace("fetch(url,{cache:'no-store'})", "fetch(embeddedAssets[url] ?? url,{cache:'no-store'})")
        source = source.replace("document.body.classList.remove('drawer-open');filterModels();draw();",
            """for(const el of app.querySelectorAll('a[download],img[src]')){
              const attr=el.matches('img')?'src':'href', key=el.getAttribute(attr);
              if(embeddedAssets[key]) {
                el.setAttribute(attr,embeddedAssets[key]);
                if(attr==='href') el.download=key.split('/').at(-1);
              }
            }
            document.body.classList.remove('drawer-open');filterModels();draw();""")
        parts.append(source)
    else:
        parts.append("const "+ref+" = (()=>{\n"+source+"\nreturn {"+",".join(names)+"};\n})();")
    return ref


compile_module(dist / "app.mjs", entry=True)
html = (dist / "index.html").read_text(encoding='utf-8').replace('href="./mark.svg"', 'href="'+assets["./mark.svg"]+'"')
html = re.sub(r'<link rel="stylesheet" href="([^"]+)">',lambda m:"<style>\n"+(dist / m[1]).read_text(encoding='utf-8')+"\n</style>",html)
script = "const embeddedAssets="+json.dumps(assets)+";\n"
portfolio = args.portfolio
if portfolio is None and (root/"config/monitor.json").is_file():
    config = json.loads((root/"config/monitor.json").read_text(encoding="utf-8-sig"))
    if "portfolioRoot" in config:
        portfolio = (root / config["portfolioRoot"]).resolve()
        if root.resolve() != portfolio and root.resolve() not in portfolio.parents:
            raise ValueError("portfolioRoot must be inside the program folder")
if portfolio:
    script += "globalThis.monitorPortfolio="+json.dumps(folder_catalog(portfolio),separators=(",",":"))+";\n"

if args.model:
    if args.model not in {m["id"] for m in manifest["models"]}:
        raise SystemExit("Unknown default model.")
    script += "if(!location.hash)history.replaceState(null,'',"+json.dumps("#/model/"+args.model)+");\n"
script += "\n".join(parts)
html = html.replace('<script type="module" src="./app.mjs"></script>',
                    '<script type="module">\n'+script.replace('</script',r'<\/script')+'\n</script>')
args.output.write_text(html, encoding='utf-8')
print(args.output.name)
