/* Lærlingjakt – teller besøk uten ID, informasjonskapsler eller lagring på enheten.
   Sender bare sidetype og hvor besøket kom fra. Teller når noen kommer utenfra, ikke ved oppdatering eller klikk inne på nettstedet. */
(function(){
  'use strict';
  try{
    if(location.hostname!=='laerlingjakt.no'||navigator.webdriver||/bot|crawl|spider|headless/i.test(navigator.userAgent))return;
    var nav=performance.getEntriesByType('navigation')[0]||{};
    if(nav.type&&nav.type!=='navigate')return;
    var ref='';try{ref=document.referrer?new URL(document.referrer).hostname:''}catch(e){}
    if(/(^|\.)laerlingjakt\.no$/.test(ref))return;
    // appen fjerner ?k= og ?f= fra adressen, derfor brukes adressen siden ble åpnet med
    var q=new URL(nav.name||location.href,location.href).searchParams,fra=(q.get('fra')||'').toLowerCase(),ua=navigator.userAgent;
    var src=/^(tiktok|snapchat|instagram|facebook|google|skole|annonse)$/.test(fra)?fra
      :q.get('k')?'klasse'
      :/tiktok/.test(ref)||/tiktok|musical_ly|bytedance/i.test(ua)?'tiktok'
      :/snapchat/.test(ref)||/snapchat/i.test(ua)?'snapchat'
      :/instagram/.test(ref)||/instagram/i.test(ua)?'instagram'
      :/facebook|fb\.com/.test(ref)||/FBAN|FBAV/.test(ua)?'facebook'
      :/(^|\.)google\./.test(ref)||ref==='com.google.android.googlequicksearchbox'?'google'
      :/(^|\.)(bing|duckduckgo|ecosia|kvasir|yahoo|qwant)\./.test(ref)?'sok'
      :ref?'annet':'direkte';
    var p=location.pathname,page=p.indexOf('/laereplass')===0?'fagside':/bedrift/.test(p)?'bedrift':'app';
    fetch('https://vkigwbkepjivuscebcgt.supabase.co/rest/v1/rpc/count_visit',{method:'POST',keepalive:true,credentials:'omit',referrerPolicy:'no-referrer',
      headers:{apikey:'sb_publishable_tOrKEcuLerjIkV2rRiikRg_f3yPUOmD','Content-Type':'application/json'},body:JSON.stringify({p_page:page,p_src:src})}).catch(function(){});
  }catch(e){}
})();
