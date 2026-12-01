import {readFileSync} from 'node:fs';
import {loadCatalog, productSummary} from '../dist/portfolio/store.mjs';
const catalog = loadCatalog(JSON.parse(readFileSync(process.argv[2],'utf8')));
for (const product of [...catalog.current,...catalog.history]) {
  for (const evaluation of product.evaluations) {
    if (!evaluation.snapshot?.cells && !evaluation.metricResults) throw Error(product.id+' '+evaluation.month+' lacks paired rows');
  }
  productSummary(product);
}
