// Handwritten reproductions only. No model output, user files or dynamic source.
const assert = require('node:assert/strict');
const {chromium} = require('playwright');
const allowed = age => age > 18;
const inclusive = age => age >= 18;
assert.deepEqual([17,18,19].map(allowed),[false,false,true]);
assert.deepEqual([17,18,19].map(inclusive),[false,true,true]);
console.log('Age boundary reproduced and corrected at 18.');

(async()=>{
  const browser=await chromium.launch({headless:true,channel:'chrome'});
  try{
    const page=await browser.newPage();
    for(const [query,expected] of [['max-width: 600px',['none','none','block']],
                                   ['width < 600px',['none','block','block']]]){
      await page.setContent('<style>@media ('+query+') { .promo { display:none } }</style><div class="promo"></div>');
      const displays=[];
      for(const width of [599,600,601]){
        await page.setViewportSize({width,height:720});
        displays.push(await page.locator('.promo').evaluate(node=>getComputedStyle(node).display));
      }
      assert.deepEqual(displays,expected);
    }
    console.log('CSS cutoff reproduced and corrected at 600 px.');
  }finally{await browser.close();}
})().catch(error=>{console.error(error);process.exitCode=1;});
