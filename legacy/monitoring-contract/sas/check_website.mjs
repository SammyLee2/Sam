import {readFile} from 'node:fs/promises';
import {join} from 'node:path';
import {pathToFileURL} from 'node:url';

const [site, staged] = process.argv.slice(2);
const moduleAt = relative => import(pathToFileURL(join(site, 'dist', relative)).href);
const readJson = async name => JSON.parse(await readFile(join(staged, name), 'utf8'));
const {validate} = await moduleAt('metrics.mjs');
const {readCells} = await moduleAt('detail/analytics.mjs');
const registry = await readJson('registry.json');
const rows = validate(registry, await readJson(registry.factFile));
const cells = readCells(registry, await readJson(registry.pairedFile), rows);
console.log(`Website validation passed for ${cells.length} paired cells and ${rows.length} marginal rows.`);
