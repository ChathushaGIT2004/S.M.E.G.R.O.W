import React, {useLayoutEffect} from 'react';

const LEGACY_ASSET_VERSION = '5.0.1';

function loadClassicScript(name){
  return new Promise((resolve,reject)=>{
    const s=document.createElement('script');
    s.src=`/legacy/js/${name}?v=${LEGACY_ASSET_VERSION}`;
    s.async=false;
    s.dataset.smegrowLegacy='1';
    s.onload=resolve;
    s.onerror=()=>reject(new Error(`Could not load ${name}`));
    document.body.appendChild(s);
  });
}

export default function LegacyFeatureHost({page,path}){
  useLayoutEffect(()=>{
    if(!page) return;
    if(page.redirect){location.replace(page.redirect);return;}

    document.title=page.title||'SMEGROW';
    document.body.className=page.bodyClass||'';
    if(page.bodyPage) document.body.dataset.page=page.bodyPage;
    else delete document.body.dataset.page;

    let cancelled=false;
    let nativeDomReady=document.readyState!=='loading';
    const markNativeReady=()=>{nativeDomReady=true;};
    if(!nativeDomReady)document.addEventListener('DOMContentLoaded',markNativeReady,{once:true});

    (async()=>{
      try{
        for(const name of page.scripts||[]){
          if(cancelled)return;
          await loadClassicScript(name);
        }
        if(nativeDomReady&&!cancelled)document.dispatchEvent(new Event('DOMContentLoaded'));
      }catch(err){
        console.error('SMEGROW page bootstrap failed:',err);
        const flash=document.getElementById('flash')||document.getElementById('authFlash');
        if(flash){flash.textContent='The page could not finish loading.';flash.className='flash show err';}
      }
    })();

    return()=>{
      cancelled=true;
      document.removeEventListener('DOMContentLoaded',markNativeReady);
    };
  },[page,path]);

  if(page?.redirect)return null;
  return <div id="reactPage" dangerouslySetInnerHTML={{__html:page?.html||''}}/>;
}
