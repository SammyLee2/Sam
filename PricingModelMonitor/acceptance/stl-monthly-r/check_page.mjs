// Execute the shipped view functions against the catalog embedded in the actual offline page.
import {readFileSync} from 'node:fs';
import assert from 'node:assert/strict';
import {loadCatalog} from '../../dist/portfolio/store.mjs';
import {showBook} from '../../dist/portfolio/view.mjs';
const page=readFileSync(process.argv[2],'utf8');
const catalog=loadCatalog(JSON.parse(page.match(/^globalThis\.monitorPortfolio=(.*);$/m)[1]));
globalThis.location={hash:''};
globalThis.document={title:''};
globalThis.ResizeObserver=class {observe(){} disconnect(){}};
const host={innerHTML:'',querySelectorAll:()=>[],addEventListener(){},removeEventListener(){}};
for(const [shelf,release,month,expected] of [
  ['current','liability-2027','202702',['2.500×','0.800×','2.000×','STL']],
  ['history','liability-2025','202611',['1.818×','0.900×','1.636×','STL']],
  ['history','liability-2025','202612',['1.209×','1.050×','1.270×','STL']]]) {
  showBook(host,catalog,shelf,release,month,'SAS / R')();
  for(const text of expected)assert.ok(host.innerHTML.includes(text),release+' '+month+' '+text);
}
showBook(host,catalog,'current',null,null,'SAS / R')();
for(const name of ['CMV','Property','Liability'])assert.ok(host.innerHTML.includes(name),name);
console.log('PASS: rendered portfolio rows and three saved STL month views with nine A/E values.');
