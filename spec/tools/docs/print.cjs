const {chromium}=require('playwright-core')
const {resolve,basename}=require('node:path')
const {pathToFileURL}=require('node:url')
const files={req:'spec/requirement_spec',analysis:'spec/requirement_analysis_spec',outline:'spec/design/outline_design_spec',detailed:'spec/design/detailed_design_spec'}
const normalize=name=>{
  if(Object.hasOwn(files,name))return files[name]+'.html'
  const stem=name.replace(/\.(?:html|md|pdf)$/,'')
  const same=Object.values(files).find(x=>basename(x)===stem)
  return (same||stem)+'.html'
}
const paths=(process.argv.length>2 ? process.argv.slice(2) : Object.keys(files)).map(normalize)
const executablePath=process.env.CHROME || (process.platform==='win32'?'C:/Program Files/Google/Chrome/Application/chrome.exe':'/Applications/Google Chrome.app/Contents/MacOS/Google Chrome')
async function make(b,path){
  const full=resolve(path)
  const dest=full.replace(/\.html$/,'.pdf')
  if(dest===full)throw Error('Expected HTML path')
  const margin={top:'21mm',bottom:'21mm',left:'22mm',right:'22mm'}
  const p=await b.newPage({viewport:{width:627,height:965}})
  const errors=[]
  p.on('pageerror',e=>errors.push(String(e)))
  await p.emulateMedia({media:'print'})
  await p.goto(pathToFileURL(full).href)
  const report=await p.evaluate(async margin=>{
    const q=s=>[...document.querySelectorAll(s)]
    await Promise.all(q('article img').map(async im=>{
      im.loading='eager'
      try{await im.decode()}catch(e){throw Error('Cannot decode '+im.getAttribute('src'))}
    }))
    await document.fonts.ready
    q('a[href]').forEach(a=>{
      const href=a.getAttribute('href')
      if(!/^(?:#|https?:|mailto:)/.test(href))a.removeAttribute('href')
    })
    const mm=96/25.4
    const capacity=297-parseFloat(margin.top)-parseFloat(margin.bottom)-1.35
    const sections=q('.sheet').map((s,i)=>{
      const height=()=>s.getBoundingClientRect().height/mm
      const initial=height()
      const figs=[...s.querySelectorAll('figure img')]
      if(initial>capacity && initial<capacity*1.45){
        let h=figs.length?Math.max(...figs.map(im=>im.getBoundingClientRect().height/mm)):0
        const threshold=Math.max(65,h*.68)
        if(initial<capacity*1.10&&(!h||initial>capacity+12))s.classList.add('compact')
        for(let j=0;j<7&&height()>capacity&&h>threshold;j++){
          const count=figs.filter(im=>im.getBoundingClientRect().height/mm>=h-1).length
          h=Math.max(threshold,h-(height()-capacity)/Math.max(count,1)-.6)
          for(const fig of s.querySelectorAll('figure'))fig.style.setProperty('--figure-height',h+'mm')
        }
        if(height()>capacity){
          for(const fig of s.querySelectorAll('figure'))fig.style.removeProperty('--figure-height')
          s.classList.remove('compact')
        }
      }
      return [i+1,Math.ceil(initial),Math.ceil(height()),s.textContent.trim().slice(0,16)]
    })
    const overflows=q('article pre,article table,article img').filter(e=>e.getBoundingClientRect().right>innerWidth+0.5).map(e=>e.innerText?.slice(0,55)||e.alt)
    return {capacity:Math.floor(capacity),sections,overflows,width:document.body.scrollWidth}
  },margin)
  console.log(full,JSON.stringify(report),errors)
  if(errors.length || report.overflows.length || report.sections.some(s=>s[2]>report.capacity+1))
    throw Error('Reader, overflow or pagination error: '+full)
  const title=await p.title()
  const version=await p.locator('article .lead').first().textContent()
  const frame='width:100%;margin:0 22mm;display:flex;justify-content:space-between;color:#41617a;font:10px Microsoft YaHei,sans-serif;'
  const headerTemplate='<div style="'+frame+'border-bottom:1px solid #aac3d4;padding-bottom:6px"><b>WORLD BUILDER</b><span>'+title.replace('World Builder ','')+'</span></div>'
  const footerTemplate='<div style="'+frame+'border-top:1px solid #aac3d4;padding-top:6px"><span>'+version.split('　').slice(0,2).join('　')+'</span><span><b class="pageNumber"></b>　/　<span class="totalPages"></span></span></div>'
  await p.pdf({path:dest,format:'A4',margin,printBackground:true,displayHeaderFooter:true,headerTemplate,footerTemplate,tagged:true,outline:true})
  await p.close()
}
;(async()=>{
  const b=await chromium.launch({executablePath,headless:true})
  try{for(const path of paths)await make(b,path)}
  finally{await b.close()}
})().catch(e=>{console.error(e);process.exitCode=1})
