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
const observations={};
for (const match of host.innerHTML.matchAll(/<tr\b[^>]*>[\s\S]*?<\/tr>/g)) {
  const row=match[0];
  const metric=row.match(/data-w-metric="(frequency|severity|pure)"/)?.[1];
  if(!metric)continue;
  const digits=[...row.matchAll(/<td class="digits">([^<]*)<\/td>/g)].map(c=>c[1]);
  const status=row.match(/class="review-state ([^"]+)"/)?.[1];
  if(digits.length!==6 || !status)continue;
  metrics[metric]={display:digits[2],state:status};
  const lastCell=row.split('<td>').at(-1);
  observations[metric]={sourceMonth:row.match(/<td class="source-date">([^<]*)<\/td>/)?.[1]??null,
    actualDisplayed:digits[0],expectedDisplayed:digits[1],unit:row.match(/<small>([^<]+)<\/small>/)?.[1]??null,decisionCode:row.match(/data-state="([^"]+)"/)?.[1]??null,
    reason:lastCell.match(/<small>([^<]+)<\/small>/)?.[1]??null};
}
const common=host.innerHTML.match(/<p class="common-reference">([\s\S]*?)<\/p>/)?.[1]?.replace(/<[^>]*>/g,'');
console.log(JSON.stringify({selected:input?.month,used:used?.month,valuation_date:used?.lossValuationDate,
  published:product.evaluations.map(e=>e.month),attempt:input?.state,reason:input?.reason??null,
  totals:used?.totals??null,contracts:used?.contracts??null,metrics,observations,
  metricResults:used?.metricResults??null,latestCommon:used?.latestCommon??null,
  commonOnScreen:common??null,exposureEvidence:used?.exposureEvidence??null,
  expected_only:input?.predictionSummary??null}));
