import assert from 'node:assert/strict';
import { chromium } from 'playwright';

const origin = process.env.CAISSA_TEST_ORIGIN ?? 'http://127.0.0.1:8765';
const fen = '2Nr1k1n/5p1p/6p1/2PN1Q2/3P3P/4P1P1/P4P2/R3K2R w KQ - 0 28';
async function post(path, data) {
  return fetch(origin + '/api/' + path, { method: 'POST', headers: {'Content-Type':'application/json', Origin:origin}, body:JSON.stringify(data) });
}
const session = await fetch(origin+'/api/session').then(r=>r.json());
assert.equal(session.hosted, true);
assert.equal(session.evaluation, 'classical');
assert.equal(session.networkSha256, null);
const state=await post('state',{fen});
assert.equal(state.status,200);
assert.equal((await state.json()).fen,fen);
const request={fen,moves:[],threads:1,hash:32,multipv:3,milliseconds:1000,inspect:true};
for (const edit of [{threads:2},{hash:64},{multipv:5},{milliseconds:3000},{moves:Array(129).fill('a1a2')}]) {
  assert.equal((await post('analyze',{...request,...edit})).status,400);
}
const analysis=await post('analyze',request);
assert.equal(analysis.status,200);
const events=await analysis.text();
assert.match(events,/event: statistics/);
assert.match(events,/event: bestmove/);
assert.match(events,/"scoreType":"mate"/);
const browser=await chromium.launch({headless:true});
try {
  for (const viewport of [{width:1440,height:900},{width:390,height:844}]) {
    const page=await browser.newPage({viewport});
    const errors=[]; page.on('pageerror',e=>errors.push(e.message));
    await page.goto(origin);
    await page.getByText('Caissa · classical evaluation · Hosted demo').waitFor();
    assert.equal(await page.locator('#time').inputValue(),'1000');
    assert.equal(await page.locator('#threads').inputValue(),'1');
    assert.equal(await page.locator('#hash').inputValue(),'32');
    await page.locator('#status').filter({hasText:'Select a piece or start an analysis.'}).waitFor();
    await page.locator('#fen').fill(fen);
    await page.locator('#load-fen').click();
    await page.locator('#move-number').filter({hasText:'Move 28'}).waitFor();
    await page.locator('#status').filter({hasText:'Select a piece or start an analysis.'}).waitFor();
    await page.locator('#inspect-search').check();
    await page.locator('#analyze').click();
    await page.locator('#status').filter({hasText:/Analysis complete/}).waitFor();
    const mate=page.locator('.pv-line').filter({hasText:'#3'}).first();
    await mate.getByRole('button',{name:'Play line'}).click();
    await page.getByText(/Checkmate/).first().waitFor();
    await page.getByText('Import or export PGN').click();
    await page.getByRole('button',{name:'Export current tree'}).click();
    await page.getByText('Exported the actual game tree, including edited variations.').waitFor();
    assert.match(await page.locator('#pgn').inputValue(),/\[FEN "/);
    assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth>innerWidth),false);
    assert.deepEqual(errors,[]);
    await page.close();
  }
} finally { await browser.close(); }
console.log('Hosted Caissa: real native analysis and mate replay, PGN, desktop/mobile, resource limits passed.');
