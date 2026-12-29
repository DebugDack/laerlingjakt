/* Lærlingjakt – liten Supabase-klient (ingen avhengigheter) */
(function(){
  'use strict';
  var U='https://vkigwbkepjivuscebcgt.supabase.co',K='sb_publishable_tOrKEcuLerjIkV2rRiikRg_f3yPUOmD';
  function now(){return Math.floor(Date.now()/1000)}
  var HOST_OK=/(^|\.)laerlingjakt\.no$|^debugdack\.github\.io$/.test(location.hostname);
  window.LJCloud=function(KEY){
    if(!HOST_OK)return null;
    var S=null;try{S=JSON.parse(localStorage.getItem(KEY))}catch(e){}
    function save(){try{S?localStorage.setItem(KEY,JSON.stringify(S)):localStorage.removeItem(KEY)}catch(e){}}
    function setSession(d){
      S={a:d.access_token,r:d.refresh_token,e:now()+(d.expires_in||3600)-60,
         u:d.user?{id:d.user.id,email:d.user.email||'',anon:!!d.user.is_anonymous}:(S&&S.u)};
      save();return S}
    async function raw(path,o){
      o=o||{};var ctl=new AbortController(),t=setTimeout(function(){ctl.abort()},o.timeout||10000);
      try{
        var h=Object.assign({apikey:K,'Content-Type':'application/json'},o.headers||{});
        if(o.token)h.Authorization='Bearer '+o.token;
        var r=await fetch(U+path,{method:o.method||'GET',headers:h,body:o.body==null?undefined:JSON.stringify(o.body),signal:ctl.signal});
        var txt=await r.text(),data=null;try{data=txt?JSON.parse(txt):null}catch(e){data=txt}
        if(!r.ok){var err=new Error((data&&(data.message||data.msg||data.error_description||data.error))||('HTTP '+r.status));err.status=r.status;err.code=data&&(data.code||data.error_code);throw err}
        return data
      }finally{clearTimeout(t)}
    }
    var pending=null;
    async function token(createAnon){
      if(S&&S.a&&S.e>now())return S.a;
      if(S&&S.r){
        if(!pending)pending=raw('/auth/v1/token?grant_type=refresh_token',{method:'POST',body:{refresh_token:S.r}})
          .then(setSession).catch(function(e){if(e.status>=400&&e.status<500){S=null;save()}throw e})
          .finally(function(){pending=null});
        try{await pending}catch(e){if(!createAnon||S)throw e}
        if(S&&S.a)return S.a;
      }
      if(createAnon){
        if(!pending)pending=raw('/auth/v1/signup',{method:'POST',body:{}}).then(setSession).finally(function(){pending=null});
        await pending;return S.a}
      return null
    }
    return {
      user:function(){return S&&S.u||null},
      rest:async function(path,o){o=Object.assign({},o||{});
        if(o.auth!==false)o.token=await token(o.auth==='anon');
        return raw('/rest/v1/'+path,o)},
      rpc:async function(fn,args,o){o=Object.assign({},o||{},{method:'POST',body:args||{}});
        if(o.auth!==false)o.token=await token(o.auth==='anon');
        return raw('/rest/v1/rpc/'+fn,o)},
      // Edge-funksjon som svarer med én JSON-linje om gangen
      stream:async function(fn,body,onLine,signal){var t=await token(true);
        var r=await fetch(U+'/functions/v1/'+fn,{method:'POST',signal:signal,headers:{apikey:K,Authorization:'Bearer '+t,'Content-Type':'application/json'},body:JSON.stringify(body)});
        if(!r.ok){var d=null;try{d=await r.json()}catch(e){}var err=new Error('HTTP '+r.status);err.status=r.status;err.code=d&&d.code;throw err}
        var rd=r.body.getReader(),dec=new TextDecoder(),buf='';
        for(;;){var x=await rd.read();buf+=x.done?dec.decode():dec.decode(x.value,{stream:true});
          var l=buf.split('\n');buf=l.pop();l.forEach(function(y){if(y.trim())onLine(JSON.parse(y))});
          if(x.done)break}},
      otp:function(email){return raw('/auth/v1/otp',{method:'POST',body:{email:email,create_user:true}})},
      verify:async function(email,code){var d=await raw('/auth/v1/verify',{method:'POST',body:{type:'email',email:email,token:code}});return setSession(d)},
      signOut:async function(){var t=S&&S.a;S=null;save();if(t){try{await raw('/auth/v1/logout',{method:'POST',token:t})}catch(e){}}},
      clear:function(){S=null;save()}
    };
  };
})();
