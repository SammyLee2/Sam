"""Bundle the static app, its named ES modules and a snapshot into portable HTML."""
import argparse
from portfolio_catalog import folder_catalog
import base64
import json
from urllib.parse import quote
import re
import subprocess
import sys
from pathlib import Path

root = Path(__file__).resolve().parents[1]
dist = root / "dist"
cli = argparse.ArgumentParser(description=__doc__)
cli.add_argument("output", nargs="?", type=Path, default=root / "Strata_Model_Monitor.html")
cli.add_argument("--model", help="Default model route when the file is opened without a hash")
cli.add_argument("--data", type=Path, required=True, help="Validated, staged snapshot")
cli.add_argument("--portfolio", type=Path, help="Main product folder containing saved monthly evaluations and History")
cli.add_argument("--catalog", type=Path, help="Validated Current and History portfolio JSON")
args = cli.parse_args()

manifest = json.loads((args.data / "registry.json").read_text(encoding='utf-8'))
files = {"./mark.svg":"image/svg+xml", "./strata-monitor.zip":"application/zip",
         "./data/registry.json":"application/json", "./data/"+manifest["factFile"]:"application/json"}
if manifest.get("pairedFile"):
    files["./data/"+manifest["pairedFile"]]="application/json"
assets = {key:"data:"+mime+";base64,"+base64.b64encode(((args.data / Path(key).name) if key.startswith("./data/") else (dist / key)).read_bytes()).decode("ascii")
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
# The launcher publishes this commit stamp next to the versioned HTML.
stamp_src = quote(manifest["snapshotId"], safe="") + ".refresh.js"
html = html.replace("</head>", '<script src="./'+stamp_src+'"></script></head>')
script = "const embeddedAssets="+json.dumps(assets)+";\n"
portfolio = args.portfolio
if portfolio:
    script += "globalThis.monitorPortfolio="+json.dumps(folder_catalog(portfolio),separators=(",",":"))+";\n"

if args.catalog:
    catalog_data = json.loads(args.catalog.read_text(encoding="utf-8"))
    script += 'globalThis.monitorPortfolio=' + json.dumps(catalog_data, separators=(",",":")) + ';\n'
    html = html.replace('<script src="./'+stamp_src+'"></script>', '')
    bootstrap = [e for shelf in ("current","history") for p in catalog_data[shelf]
                 for e in p["evaluations"] if e.get("state")=="ready" and e.get("registry")]
    entry = max(bootstrap, key=lambda e:e["month"]) if bootstrap else None
    boot = dict(entry["registry"] if entry else manifest, source="Monthly SAS / R")
    def embed(obj):
        data = json.dumps(obj, separators=(",",":")).encode("utf-8")
        return "data:application/json;base64," + base64.b64encode(data).decode("ascii")
    assets["./data/registry.json"] = embed(boot)
    if entry:
        for name, field in (("facts","factFile"),("paired","pairedFile")):
            assets["./data/"+boot[field]] = embed(entry[name])
    script = "const embeddedAssets="+json.dumps(assets)+";\n"+script.split(";\n",1)[1]
if args.model:
    if args.model not in {m["id"] for m in manifest["models"]}:
        raise SystemExit("Unknown default model.")
    script += "if(!location.hash)history.replaceState(null,'',"+json.dumps("#/model/"+args.model)+");\n"
script += "\n".join(parts)
html = html.replace('<script type="module" src="./app.mjs"></script>',
                    '<script type="module">\n'+script.replace('</script',r'<\/script')+'\n</script>')
args.output.write_text(html, encoding='utf-8')
print(args.output.name)
