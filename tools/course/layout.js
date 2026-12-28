async () => {
  await document.fonts.ready;
  const main=document.querySelector('main');
  const groups=[...document.querySelectorAll('article')];
  const sections=groups.filter(g=>g.dataset.toc);
  const tocCount=Math.ceil(sections.length/22);
  let n=1+tocCount, worst=1;
  const stats=[], pages=[];
  const newPage=(title='', index=++n)=>{
    const sheet=document.createElement('div');
    sheet.className='sheet';
    sheet.innerHTML='<header><span>WORLD BUILDER　 /　'+document.body.dataset.doc+'</span><span>'+document.body.dataset.version+'　 ·　 '+document.body.dataset.name+'</span></header><div class="inner"><div class="core"></div></div><footer><span>WIR-C2　 /　 右手 ENU · 米 · 弧度　 /　 平台文件为派生成果</span><b>'+String(index).padStart(3,'0')+'</b></footer>';
    if(title)sheet.querySelector('header span').textContent=title;
    main.append(sheet);
    pages.push(sheet);
    return sheet.querySelector('.core');
  };
  function finish(page) {
    const available=page.parentNode.clientHeight-4;
    const h=page.offsetHeight;
    let ratio=Math.min(1,available/h);
    if(ratio<1){
      page.style.zoom=ratio;
      for(let i=0;i<4 && page.getBoundingClientRect().height>available;i++){
        ratio*=available/page.getBoundingClientRect().height*.99;
        page.style.zoom=ratio;
      }
    }
    worst=Math.min(worst,ratio);
    stats.push([n,Math.round(h/available*100),page.innerText.slice(0,49)]);
  }
  const toc=[];
  for(const group of groups){
    let page=newPage();
    const title=group.dataset.toc;
    if(title){
      page.parentNode.parentNode.id='p'+n;
      toc.push([title,n]);
    }
    if(group.classList.contains('fixed')){
      page.append(...group.children);
    }else{
      const first=pages.length;
      const children=[...group.children];
      const blocks=[];
      let pending=[];
      for(const el of children){
        if(el.matches('h2,h3,h4')||el.matches('.eyebrow')){pending.push(el);continue;}
        if(el.matches('table') && el.rows.length>7){
          let rows=[...el.tBodies[0].rows];
          const count=Math.ceil(rows.length/5);
          const size=Math.ceil(rows.length/count);
          while(rows.length){
            const t=el.cloneNode(false);
            if(el.tHead)t.append(el.tHead.cloneNode(true));
            t.createTBody().append(...rows.splice(0,size));
            blocks.push([...pending,t]);pending=[];
          }
        }else{
          blocks.push([...pending,el]);pending=[];
        }
      }
      if(pending.length)blocks.push(pending);
      for(const block of blocks){
        let item=document.createElement('div');item.className='block';item.append(...block);
        page.append(item);
        if(page.childElementCount>1 && page.offsetHeight>page.parentNode.clientHeight*1.055){
          item.remove();
          finish(page);
          page=newPage(group.dataset.toc?.slice(0,38)+'　/　续');
          page.append(item);
        }
      }
      if(pages.length>first){
        const before=pages.at(-2).querySelector('.core');
        while(before.childElementCount>1 && page.offsetHeight<before.offsetHeight*.81){
          const el=before.lastElementChild;
          if(el.offsetHeight+page.offsetHeight>before.offsetHeight*.82)break;
          page.prepend(el);
        }
        stats.at(-1)[1]=Math.round(before.getBoundingClientRect().height*100/before.parentNode.clientHeight);
      }
    }
    finish(page);
    group.remove();
  }
  const cover=main.firstElementChild;
  let marker=cover;
  for(let i=0;i<tocCount;i++){
    const page=newPage('',i+2);
    page.innerHTML='<div class="eyebrow">CONTENTS　 /　 '+(i+1)+' · '+tocCount+'</div><h2>目录</h2>';
    for(const [label,num] of toc.slice(i*22,i*22+22)){
      const link=document.createElement('a');
      link.className='toc';link.href='#p'+num;link.textContent=label;
      const number=document.createElement('b');number.textContent=num;link.append(number);page.append(link);
    }
    marker.after(page.parentNode.parentNode);
    marker=page.parentNode.parentNode;
  }
  const bad=pages.filter(p=>{
    const el=p.querySelector('.inner'), c=el.firstChild;
    return c.scrollWidth>c.clientWidth+3 || c.getBoundingClientRect().bottom>el.getBoundingClientRect().bottom+1;
  }).map(p=>p.querySelector('footer b').textContent);
  return {n,worst,bad,stats};
}
