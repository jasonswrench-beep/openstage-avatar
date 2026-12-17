// SPDX-License-Identifier: Apache-2.0
// One ungraded lesson. Keep only the bookmark and played portions in the LMS.
(function () {
  'use strict';
  const get=id=>document.getElementById(id);
  const cfg=JSON.parse(get('lesson').textContent).tracking;
  const media=get('video'), message=get('progressMessage'), meter=get('coverage');
  const finish=get('completeLesson'), revisit=get('unwatched'), retry=get('retrySave');
  const modern=cfg.version==='2004';
  const prefix=modern?'cmi.':'cmi.core.';
  const status=prefix+(modern?'completion_status':'lesson_status');
  const location=prefix+(modern?'location':'lesson_location');
  const methods=modern?['Initialize','GetValue','SetValue','Commit','Terminate','GetLastError']:
    ['LMSInitialize','LMSGetValue','LMSSetValue','LMSCommit','LMSFinish','LMSGetLastError'];
  const duration=cfg.duration;
  const bins=new Uint8Array(Math.ceil(duration*10));
  const automatic=cfg.percent!==null;
  const started=performance.now();
  let api,open=false,locked=false,completed=false,confirmed=false,failed=false;
  let elapsed=0,bookmark=0,percent=0,ready=false;
  function display(text,error=false){
    if(message.textContent!==text)message.textContent=text;
    message.classList.toggle('warning',error);
  }
  function find(start){
    let w=start;
    for(let i=0;w && i<32;i++){
      try{
        const a=w[modern?'API_1484_11':'API'];
        if(a && methods.every(k=>typeof a[k]==='function'))return a;
        if(w===w.parent)break;
        w=w.parent;
      }catch(_){break}
    }
    return null;
  }
  function call(i,...args){
    const value=api[methods[i]](...args);
    if(i===1){
      const code=String(api[methods[5]]());
      if(code!=='0' && !(modern && code==='403'))throw Error('LMS read failed');
      return String(value||'');
    }
    if(String(value).toLowerCase()!=='true')throw Error('LMS write failed');
  }
  function sessionTime(){
    const cs=Math.min(3599999999,Math.max(0,Math.round((performance.now()-started)/10)));
    if(modern)return 'PT'+(cs/100).toFixed(2)+'S';
    const pad=n=>String(Math.floor(n)).padStart(2,'0');
    return pad(cs/360000)+':'+pad(cs/6000%60)+':'+pad(cs/100%60)+'.'+pad(cs%100);
  }
  function update(){
    const played=media.played;
    // Intersect native played ranges with the midpoint of each 0.1 s interval.
    // Seeking creates gaps and replaying a section never adds it twice.
    for(let r=0;r<played.length;r++){
      const a=played.start(r), b=played.end(r);
      for(let i=Math.max(0,Math.floor(a*10));i<Math.min(bins.length,Math.ceil(b*10));i++){
        const midpoint=(i/10+Math.min(duration,(i+1)/10))/2;
        if(midpoint>=a && midpoint<b)bins[i]=1;
      }
    }
    percent=100*bins.reduce((sum,x)=>sum+x,0)/bins.length;
    meter.value=percent;
    if(ready && Number.isFinite(media.currentTime))bookmark=Math.min(duration,Math.max(0,media.currentTime));
    if(automatic && percent>=cfg.percent)completed=true;
    revisit.hidden=!automatic || completed || bookmark<duration-.15 || bins.indexOf(0)<0;
  }
  function report(){
    if(failed || locked || !open)return;
    finish.hidden=automatic || completed;
    if(completed && confirmed)display('Complete · Saved to your learning platform');
    else if(!automatic)display('After watching or reading the transcript, select Mark complete.');
    else display(Math.floor(percent)+'% watched · Watch '+cfg.percent+'% to complete this lesson.');
  }
  function save(){
    if(!open || locked)return;
    update();
    try{
      const set=(key,value)=>call(2,key,String(value));
      const resume=JSON.stringify({id:cfg.id,seen:bins.join(''),at:bookmark.toFixed(3)});
      set('cmi.suspend_data',resume);
      set(location,bookmark.toFixed(3));
      if(modern)set('cmi.progress_measure',(percent/100).toFixed(5));
      set(prefix+'session_time',sessionTime());
      set(prefix+'exit',completed?(modern?'normal':''):'suspend');
      set(status,completed?'completed':'incomplete');
      call(3,'');
      confirmed=completed;
      failed=false;retry.hidden=true;
      elapsed=performance.now();
      report();
    }catch(_){
      failed=true;retry.hidden=false;
      display('Progress could not be saved. Check your connection and retry before leaving.',true);
    }
  }
  function end(){
    if(!open)return;
    save();
    open=false;
    try{call(4,'')}catch(_){display('The learning platform did not confirm the end of this session.',true)}
  }
  function load(){
    const mode=call(1,prefix+(modern?'mode':'lesson_mode'));
    const credit=call(1,prefix+'credit');
    const previous=call(1,status);
    locked=mode!=='normal'||credit==='no-credit'||['completed','passed','failed'].includes(previous);
    if(locked){
      meter.hidden=true;
      display(['completed','passed'].includes(previous)?'Previously completed · Review only':'Review only · No changes will be recorded.');
      return;
    }
    const raw=call(1,'cmi.suspend_data');
    if(raw && call(1,prefix+'entry')!=='ab-initio'){
      let data=null;
      try{data=JSON.parse(raw)}catch(_){}
      if(data && data.id===cfg.id && typeof data.seen==='string' && data.seen.length===bins.length &&
          /^[01]+$/.test(data.seen) && Number.isFinite(Number(data.at))){
        bins.set(Array.from(data.seen,Number));
        bookmark=Math.max(0,Math.min(duration,Number(data.at)));
      }
    }
    function restore(){
      if(ready || !open)return;
      ready=true;
      if(bookmark>=duration-.05 && bins.indexOf(0)>=0)bookmark=bins.indexOf(0)/10;
      if(bookmark>0 && bookmark<duration)media.currentTime=bookmark;
    }
    if(media.readyState>=1)restore();
    else media.addEventListener('loadedmetadata',restore,{once:true});
    meter.hidden=!automatic;
    finish.onclick=()=>{completed=true;save()};
    retry.onclick=save;
    revisit.onclick=()=>{
      const gap=bins.indexOf(0);
      if(gap>=0)media.currentTime=gap/10;
      revisit.hidden=true;
    };
    media.addEventListener('timeupdate',()=>{
      if(!open)return;
      update();
      if(!failed && ((completed && !confirmed)||performance.now()-elapsed>=10000))save();
      else report();
    });
    for(const event of ['pause','ended','seeked'])media.addEventListener(event,save);
    document.addEventListener('visibilitychange',()=>{if(document.hidden)save()});
    save();
  }
  try{
    api=find(window);
    if(!api){try{api=find(window.opener)}catch(_){}}
    if(!api){display('Preview only · Launch from your learning platform to save progress.');return}
    call(0,'');
    open=true;
    window.addEventListener('pagehide',end);
    window.addEventListener('unload',end);
    load();
  }catch(_){
    locked=true;
    display('Progress is unavailable. Reopen the lesson from your learning platform.',true);
  }
})();
