// Additional holdout. Supply only independently reviewed copies of rules.js.
const {chromium} = require('playwright');
const {readFileSync} = require('node:fs');
const {basename} = require('node:path');
const assert = require('node:assert/strict');

async function test(browser, file) {
  assert.equal(basename(file), 'rules.js');
  const source = readFileSync(file, 'utf8');
  assert.ok(source.length <= 65536 && !/<\/script/i.test(source));
  const context = await browser.newContext({offline:true, serviceWorkers:'block', acceptDownloads:false});
  try {
    const page = await context.newPage();
    await context.route('**/*', route=>route.abort());
    await page.route('https://review.invalid/',r=>r.fulfill({
      contentType:'text/html',body:'<!doctype html><body></body>'
    }),{times:1});
    await page.goto('https://review.invalid/');
    const policy = "default-src 'none'; script-src 'unsafe-inline'; base-uri 'none'; form-action 'none'";
    await page.evaluate(src=>new Promise(resolve=>{
      const frame = document.createElement('iframe');
      frame.sandbox = 'allow-scripts';
      frame.onload = ()=>resolve(true);
      frame.srcdoc = src;
      document.body.appendChild(frame);
    }), '<meta http-equiv="Content-Security-Policy" content="'+policy+'"><script>'+source+'</script>');
    const result = await page.frames()[1].evaluate(()=>{
      let checks = 0;
      const test = (s, dir, expected) => {
        const before = JSON.stringify(s);
        const actual = move(s,dir);
        if (before !== JSON.stringify(s)) throw Error('Mutated state');
        if (expected === null) {
          if (actual !== s) throw Error('Unexpected move');
        } else if (actual === s || actual.player !== expected || actual.moves !== 1
                   || actual.crates[0] !== expected + (expected - 24)) {
          throw Error('Legal push blocked');
        }
        checks++;
      };
      const middle = ['#######','#-----#','#-----#','#--P--#','#-----#','#-----#','#######'];
      for (const dir of ['bad','','north','RIGHT']) test(loadLevel(middle),dir,null);
      for (const [dir,d] of [['up',-7],['down',7],['left',-1],['right',1]]) {
        const s = loadLevel(middle);
        s.crates = [24+d,24+2*d];
        s.pads = [8,40];
        test(s,dir,null);
        s.crates.reverse();
        s.pads = [8,24+2*d];
        test(s,dir,null);
        s.crates = [24+d];
        s.pads = [24+2*d];
        test(s,dir,24+d);
      }
      return checks;
    });
    assert.equal(result,16);
  } finally { await context.close(); }
}

async function main() {
  assert.ok(process.argv.length > 2);
  const browser = await chromium.launch({channel:'chrome',chromiumSandbox:true});
  try {
    for (const file of process.argv.slice(2)) {
      await test(browser,file);
      console.log('16 holdout checks passed');
    }
  } finally {await browser.close();}
}
main().catch(error=>{console.error(error);process.exitCode=1;});
