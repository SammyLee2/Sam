import {readFileSync} from 'node:fs';
import {join} from 'node:path';
import {pathToFileURL} from 'node:url';
const [app, shelf, month] = process.argv.slice(2);
const load = file => import(pathToFileURL(join(app,'dist',file)).href);
const {loadCatalog,periodOf} = await load('portfolio/store.mjs');
const {showBook} = await load('portfolio/view.mjs');
const page = readFileSync(join(app,'state','Monthly_Monitor.html'),'utf8');
const data = JSON.parse(page.match(/^globalThis\.monitorPortfolio=(.*);$/m)[1]);
const catalog = loadCatalog(data);
const product = catalog[shelf].find(p=>p.coverageId==='stl');
const {input,used} = periodOf(product,month || null);
globalThis.location={hash:''};
globalThis.document={title:''};
globalThis.ResizeObserver=class {observe(){} disconnect(){}};
const host={innerHTML:'',querySelectorAll:()=>[],addEventListener(){},removeEventListener(){}};
showBook(host,catalog,shelf,product.id,month || null,'SAS / R')();
const metrics={};
for (const match of host.innerHTML.matchAll(/data-w-metric="(frequency|severity|pure)" aria-pressed="[^"]*">[\s\S]*?<\/tr>/g)) {
  const row=match[0];
  const cells=[...row.matchAll(/<td class="digits">([^<]+)<\/td>/g)].map(c=>c[1]);
  if(cells.length!==6)continue;
  const status=row.match(/class="review-state ([^"]+)"/)[1];
  metrics[match[1]]={display:cells[2],state:status};
}
console.log(JSON.stringify({selected:input?.month,used:used?.month,valuation_date:used?.lossValuationDate,
  published:product.evaluations.map(e=>e.month),attempt:input?.state,reason:input?.reason??null,
  totals:used?.totals??null,contracts:used?.contracts??null,metrics,
  expected_only:input?.predictionSummary??null}));
