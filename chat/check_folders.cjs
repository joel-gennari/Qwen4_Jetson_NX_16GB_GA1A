// Real file handles in a disposable browser profile. No access to the user's folders.
module.exports=async function checkFolders(page,check){
  await page.waitForSelector('#send:enabled');
  const sent=[];
  const record=request=>{
    if(request.method()==='POST'&&request.url().endsWith('/api')){
      const data=request.postDataJSON();
      if(['preview','prepare','confirm','send'].includes(data.op))sent.push(data);
    }
  };
  page.on('request',record);
  await page.evaluate(async()=>{
    const base=await navigator.storage.getDirectory();
    const book=await base.getDirectoryHandle('Story',{create:true});
    window.showDirectoryPicker=async({mode})=>mode==='read'?book:base;
    window.writeChapter=async(name,text)=>{
      const file=await book.getFileHandle(name,{create:true});
      const stream=await file.createWritable();
      await stream.write(text);
      await stream.close();
    };
    await window.writeChapter('agents.md','Use first person.');
    await window.writeChapter('chapter.txt','The sea was calm.');
    await window.writeChapter('outline.md','Private ending');
    await window.writeChapter('.hidden.md','Hidden note');
    await window.writeChapter('credentials.txt','Never select this');
  });
  await page.click('#folder-toggle');
  await page.click('#folder-open');
  const guide=page.getByRole('checkbox',{name:'agents.md',exact:true});
  await guide.waitFor();
  check(await guide.isChecked()&&await page.locator('#folder-list label').count()===3&&
    !await page.isVisible('#folder-guide'),'Default guidance or file filter');
  await page.fill('#folder-search','chapter');
  await page.getByRole('checkbox',{name:'chapter.txt'}).check();
  await page.getByRole('button',{name:'View chapter.txt'}).click();
  await page.waitForSelector('#inspect[open]');
  check(await page.textContent('#source')==='The sea was calm.'&&!sent.length,'Local view sent a request');
  await page.click('#inspect button');
  await page.click('#folder-hide');
  await page.fill('#ask','Continue the story.');
  await page.click('#preview');
  await page.waitForSelector('#inspect[open]');
  const text=await page.textContent('#source');
  check(text.includes('Use first person.')&&text.includes('The sea was calm.')&&
    sent[0].attachments.length===2&&!JSON.stringify(sent).includes('Private ending'),'Selection leaked or missing');
  await page.click('#inspect button');
  await page.evaluate(()=>window.writeChapter('chapter.txt','The sea changed.'));
  await page.click('#send');
  await page.locator('#status').filter({hasText:'context changed'}).waitFor();
  await page.click('#preview');
  await page.waitForSelector('#inspect[open]');
  await page.click('#inspect button');
  await page.click('#send');
  await page.locator('#status').filter({hasText:'tokens reused'}).waitFor();
  check(sent.at(-1).op==='confirm'&&sent.at(-1).attachments[1].text==='The sea changed.'&&
    !(await page.textContent('#messages')).includes('The sea changed.'),'Confirmation context');
  await page.click('#reset');
  await page.waitForSelector('#intro');
  await page.click('#folder-toggle');
  await page.click('#folder-new');
  await page.fill('#project-name','Story');
  await page.click('#create-project button[type=submit]');
  await page.locator('#new-project-error').filter({hasText:'taken'}).waitFor();
  await page.fill('#project-name','New story');
  await page.fill('#project-guide','Keep the setting consistent.');
  await page.click('#create-project button[type=submit]');
  await page.locator('#folder-name').filter({hasText:'New story'}).waitFor();
  check(await page.getByRole('checkbox',{name:'AGENTS.md'}).isChecked()&&await page.evaluate(async()=>{
    const base=await navigator.storage.getDirectory();
    async function contents(folder,file){
      const dir=await base.getDirectoryHandle(folder);
      return (await (await dir.getFileHandle(file)).getFile()).text();
    }
    return await contents('New story','AGENTS.md')==='Keep the setting consistent.\n'&&
      await contents('Story','agents.md')==='Use first person.';
  }),'Missing new guide or changed original');
  await page.click('#folder-remove');
  await page.click('#folder-hide');
  check(await page.isHidden('#folder-attached'),'Stale attachment');
  page.off('request',record);
};
