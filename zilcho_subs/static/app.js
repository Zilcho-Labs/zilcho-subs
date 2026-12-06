const $=s=>document.querySelector(s);
let state=null,view='library',settingsLoaded=false,editing=null,refreshing=false,showArchived=false,archivedJobs=[];
const selected=new Set();
const FINISHED=['completed','failed','skipped','cancelled'];
// Removing only deletes the list entry; say so, and warn when the result lives only in app data.
const appOnly=job=>Object.values(job.outputs).some(p=>String(p).startsWith('config:exports/'));
// Removing only clears the list entry, so it doesn't ask, unless a subtitle exists only inside the app.
function okToRemove(jobs){const n=jobs.filter(appOnly).length;return !n||confirm((n===1?'1 subtitle is':n+' subtitles are')+' only stored inside Zilcho Subs (translated SRTs without a video). Download them first if you still need them.\n\nRemove anyway?');}
function cleanup(statuses,action,archived){return async()=>{if(action==='remove'&&!okToRemove((archived?archivedJobs:state.jobs).filter(j=>statuses.includes(j.status))))return;const r=await api('/jobs/cleanup',{statuses,action,archived});toast((r.count===1?'1 job':r.count+' jobs')+(action==='archive'?' archived.':' removed.'));};}
// Jobs that Cancel can still stop (a job already "cancelling" is on its way).
const CANCELABLE=['queued','running','pausing','paused'];
const jobCount=n=>n===1?'1 job':n+' jobs';
// Acts on the selected jobs the action applies to: cancel → waiting/running ones, the rest → finished ones.
function selection(act){return async()=>{const jobs=(showArchived?archivedJobs:state.jobs).filter(j=>selected.has(j.id)&&(act==='cancel'?CANCELABLE:FINISHED).includes(j.status));if(!jobs.length)return;
 if(act==='remove'&&!okToRemove(jobs))return;
 if(act==='cancel'&&jobs.length>1&&!confirm('Cancel '+jobCount(jobs.length)+'? Running jobs stop and lose their progress; waiting jobs are taken off the queue. You can Retry them later.'))return;
 const r=await api('/jobs/selection',{ids:jobs.map(j=>j.id),action:act});jobs.forEach(j=>selected.delete(j.id));toast(jobCount(r.count)+({archive:' archived.',unarchive:' restored.',remove:' removed.',cancel:' cancelled.'})[act]);};}
function pickAll(jobs){return async()=>jobs.forEach(j=>selected.add(j.id));}
// A toolbar button that stays visible but can't be clicked when it would do nothing.
function tool(text,callback,enabled,cls='quiet'){const b=action(text,callback,cls);if(!enabled){b.disabled=true;b.onclick=null;}return b;}
let onlyPicked=false,selectMode=false,jobFilter='all';
const JOB_GROUPS={all:['All',()=>true],active:['Running & waiting',j=>['queued','running','cancelling','pausing','paused'].includes(j.status)],done:['Done',j=>['completed','skipped'].includes(j.status)],failed:['Failed',j=>['failed','cancelled'].includes(j.status)]};
function renderJobFilter(list){const box=$('#job-filter');box.replaceChildren();
 for(const key of Object.keys(JOB_GROUPS)){const [label,test]=JOB_GROUPS[key],n=list.filter(test).length;
  const b=node('button',label+(key==='all'?'':' ('+n+')'));b.type='button';b.setAttribute('aria-pressed',String(jobFilter===key));if(jobFilter===key)b.className='active';
  b.onclick=()=>{jobFilter=key;renderJobs();};box.append(b);}}
function moreMenu(controls,items){const real=items.filter(Boolean);if(!real.length)return;
 const d=node('details',undefined,'more'),row=node('div',undefined,'more-row');const sum=node('summary','More ▾');d.append(sum);row.append(...real);d.append(row);controls.append(d);}// "Show selected only": the list shows just the ticked jobs
function renderJobTools(){const tools=$('#job-tools');tools.replaceChildren();const recent=state.jobs,list=showArchived?archivedJobs:recent;
 for(const id of [...selected])if(!list.some(j=>j.id===id))selected.delete(id);
 if(!selected.size)onlyPicked=false;
 const finished=list.filter(j=>FINISHED.includes(j.status)),waiting=list.filter(j=>CANCELABLE.includes(j.status));
 const picked=list.filter(j=>selected.has(j.id)),toCancel=picked.filter(j=>CANCELABLE.includes(j.status)).length,toClear=picked.filter(j=>FINISHED.includes(j.status)).length;
 const pickRow=node('div',undefined,'job-tools-row'),actRow=node('div',undefined,'job-tools-row');
 if(selected.size)selectMode=true;
 if(list.length&&!selectMode)actRow.append(tool('Select jobs',async()=>{selectMode=true;},true,'secondary'));
 if(list.length&&selectMode){
  const count=node('button',selected.size?(onlyPicked?'Showing '+selected.size+' selected · show all jobs':selected.size+' selected · show only these'):'Nothing selected','job-tools-count');count.type='button';
  if(selected.size){count.title=onlyPicked?'Show every job again':'List only the selected jobs';count.setAttribute('aria-pressed',String(onlyPicked));count.onclick=()=>{onlyPicked=!onlyPicked;renderJobs();};}else count.disabled=true;
  pickRow.append(count,tool('Select all ('+list.length+')',pickAll(list),selected.size<list.length));
  if(waiting.length&&!showArchived)pickRow.append(tool('Select waiting & running ('+waiting.length+')',pickAll(waiting),waiting.some(j=>!selected.has(j.id))));
  if(finished.length)pickRow.append(tool('Select finished ('+finished.length+')',pickAll(finished),finished.some(j=>!selected.has(j.id))));
  pickRow.append(tool('Clear selection',async()=>selected.clear(),selected.size>0),tool('Done selecting',async()=>{selected.clear();selectMode=false;},true,'secondary'));}
 if(selected.size){
  if(toCancel)actRow.append(action('Cancel selected ('+toCancel+')',selection('cancel'),'secondary'));
  if(toClear)actRow.append(action('Remove selected ('+toClear+')',selection('remove'),'secondary'),action(showArchived?'Restore selected ('+toClear+')':'Archive selected ('+toClear+')',selection(showArchived?'unarchive':'archive'),'quiet'));}
 else if(showArchived){actRow.append(action('Back to recent jobs',async()=>{showArchived=false;},'quiet'));if(archivedJobs.length)actRow.append(action('Remove all archived',cleanup(FINISHED,'remove',true),'quiet'));}
 else{const done=recent.filter(j=>['completed','skipped'].includes(j.status)).length,failed=recent.filter(j=>['failed','cancelled'].includes(j.status)).length;
  if(done)actRow.append(action('Archive completed ('+done+')',cleanup(['completed','skipped'],'archive',false),'quiet'));
  if(failed)actRow.append(action('Clear failed ('+failed+')',cleanup(['failed','cancelled'],'remove',false),'quiet'));
  if(state.archived_count)actRow.append(action('Archived ('+state.archived_count+')',async()=>{showArchived=true;},'quiet'));}
 for(const row of [pickRow,actRow])if(row.childElementCount)tools.append(row);}

const titles={queue:'History',library:'Your library',monitor:'Library status',subtitles:'Translate existing subtitles',models:'Models & Languages',settings:'Settings',account:'My Account'};
function node(tag,text,cls){const e=document.createElement(tag);if(text!==undefined)e.textContent=text;if(cls)e.className=cls;return e;}
let tipSeq=0;
function upgradeTips(root){
 for(const t of (root||document).querySelectorAll('[data-tip]')){
  if(t.dataset.tipReady)continue;
  t.dataset.tipReady='1';
  const id='tip-'+(++tipSeq),bubble=node('span',t.dataset.tip,'tip-bubble');
  bubble.id=id;bubble.setAttribute('role','tooltip');
  if(!t.hasAttribute('tabindex'))t.setAttribute('tabindex','0');
  t.setAttribute('aria-describedby',id);
  if(!t.hasAttribute('aria-label')&&t.textContent.trim()==='?')t.setAttribute('aria-label','More information');
  t.append(bubble);
  const place=()=>{
   t.classList.remove('tip-down');
   bubble.style.setProperty('--shift','0px');
   let r=bubble.getBoundingClientRect();
   if(r.top<8&&t.getBoundingClientRect().bottom+r.height+16<=window.innerHeight){t.classList.add('tip-down');r=bubble.getBoundingClientRect();}
   const m=8;let shift=0;
   if(r.left<m)shift=m-r.left;
   else if(r.right>window.innerWidth-m)shift=window.innerWidth-m-r.right;
   bubble.style.setProperty('--shift',shift+'px');
  };
  t.addEventListener('mouseenter',place);
  t.addEventListener('focus',place);
  t.addEventListener('keydown',e=>{if(e.key==='Escape')t.blur();});
  t.addEventListener('click',e=>{e.preventDefault();e.stopPropagation();if(document.activeElement===t)t.blur();else{t.focus();place();}});
 }
}
document.addEventListener('click',e=>{const open=document.activeElement;if(open&&open.classList&&open.classList.contains('tip')&&!open.contains(e.target))open.blur();});
function toast(text){$('#toast').textContent=text;$('#toast').hidden=false;clearTimeout(toast.timer);toast.timer=setTimeout(()=>$('#toast').hidden=true,6500);}
async function api(path,body,method){const r=await fetch('/api'+path,{method:method||(body===undefined?'GET':'POST'),credentials:'same-origin',headers:body===undefined?{}:{'Content-Type':'application/json'},body:body===undefined?undefined:JSON.stringify(body)});if(!r.ok){let detail='Request failed';try{detail=(await r.json()).detail;}catch{}if(r.status===401)showLogin();throw Error(typeof detail==='string'?detail:JSON.stringify(detail));}return r.json();}
function showLogin(){$('#login').hidden=false;$('#app').hidden=true;settingsLoaded=false;state=null;}
function showApp(){$('#login').hidden=true;$('#app').hidden=false;}
// Old page names still work: Song lyrics is part of Library, Subtitle quality is History > Quality, Coverage is Library status, Language packs is Models & Languages > Packs.
const VIEW_ALIASES={music:'library',quality:'queue',coverage:'monitor',languages:'models'};
let queueTab='jobs',modelsTab='speech',aboutLoaded=false;
function setQueueTab(tab){queueTab=tab;document.querySelectorAll('[data-queue-tab]').forEach(b=>{const on=b.dataset.queueTab===tab;b.classList.toggle('active',on);b.setAttribute('aria-pressed',String(on));});$('#queue-jobs').hidden=tab!=='jobs';$('#queue-completed').hidden=tab!=='completed';if(tab==='completed')loadQuality(0);}
document.querySelectorAll('[data-queue-tab]').forEach(b=>b.onclick=()=>setQueueTab(b.dataset.queueTab));
function setModelsTab(tab){modelsTab=tab;document.querySelectorAll('[data-models-tab]').forEach(b=>{const on=b.dataset.modelsTab===tab;b.classList.toggle('active',on);b.setAttribute('aria-pressed',String(on));});$('#models-pane-speech').hidden=tab!=='speech';$('#models-pane-packs').hidden=tab!=='packs';}
document.querySelectorAll('[data-models-tab]').forEach(b=>b.onclick=()=>setModelsTab(b.dataset.modelsTab));
function setSettingsGroup(group){document.querySelectorAll('#settings-nav [data-group]').forEach(b=>{const on=b.dataset.group===group;b.classList.toggle('active',on);b.setAttribute('aria-pressed',String(on));});document.querySelectorAll('.settings-stack [data-group]').forEach(el=>{el.hidden=group!=='all'&&el.dataset.group!==group;});}
document.querySelectorAll('#settings-nav [data-group]').forEach(b=>b.onclick=()=>setSettingsGroup(b.dataset.group));
function chooseView(asked){if(asked==='credits'){openAbout().catch(e=>toast(e.message));return;}
 const name=VIEW_ALIASES[asked]||asked,was=view;view=name;document.querySelectorAll('.view').forEach(e=>e.hidden=e.id!==name);document.querySelectorAll('nav [data-view]').forEach(e=>e.classList.toggle('active',e.dataset.view===name));$('#page-title').textContent=titles[name]||'Zilcho Subs';
 $('#legend-row').hidden=name!=='library';
 $('#shell').classList.toggle('no-side',name==='queue'||name==='settings'||name==='account');$('#side-queue').classList.remove('open');document.body.classList.remove('queue-open');$('#queue-toggle').setAttribute('aria-expanded','false');
 if(name==='library')browse().catch(e=>toast(e.message));
 if(name==='settings')loadApiKey().catch(e=>toast(e.message));else if(was==='settings')hideNewKey();
 if(name==='queue'){if(asked==='quality')setQueueTab('completed');else if(queueTab==='completed')loadQuality(0);}
 if(name==='models'&&asked==='languages')setModelsTab('packs');
 if(name==='monitor'&&(asked==='coverage'||was!=='monitor'))setStatusTab('coverage');}
document.querySelectorAll('[data-view]').forEach(e=>e.onclick=()=>chooseView(e.dataset.view));
$('#library-options-toggle').onclick=()=>{const p=$('#library-options');p.hidden=!p.hidden;$('#library-options-toggle').setAttribute('aria-expanded',String(!p.hidden));};
async function openAbout(){const d=$('#about-dialog');if(!aboutLoaded){const info=await api('/about');$('#about-version').textContent=info.name+' v'+info.version+' · '+info.author;$('#about-summary').textContent=info.summary;$('#about-notices').textContent=info.notices_text;$('#about-ffmpeg').textContent=[info.ffmpeg_version,info.ffmpeg_license].filter(Boolean).join('\n\n');$('#about-license').textContent=info.license_text;aboutLoaded=true;}d.showModal();}
$('#about-btn').onclick=()=>openAbout().catch(e=>toast(e.message));
$('#about-close').onclick=()=>$('#about-dialog').close();
$('#login-form').onsubmit=async e=>{e.preventDefault();try{await api('/login',{password:$('#password').value});$('#password').value='';showApp();await refresh();chooseView(view);}catch(error){toast(error.message);}};
$('#logout').onclick=async()=>{try{await api('/auth/sign-out',{});}catch{}try{await api('/logout',{});}catch{}location.href='/signin';};
function action(text,callback,cls='secondary'){const button=node('button',text,cls);button.type='button';button.onclick=async()=>{button.disabled=true;try{await callback();await refresh();}catch(e){toast(e.message);}finally{button.disabled=false;}};return button;}
function renderJobs(){renderJobTools();const all=showArchived?archivedJobs:state.jobs;renderJobFilter(all);const shown=all.filter(JOB_GROUPS[jobFilter][1]),jobs=onlyPicked?shown.filter(j=>selected.has(j.id)):shown,container=$('#jobs');container.replaceChildren();$('#jobs-title').textContent=showArchived?'Archived jobs':'Recent jobs';$('#stat-waiting').textContent=state.jobs.filter(j=>['queued','running','cancelling','pausing','paused'].includes(j.status)).length;$('#stat-complete').textContent=state.jobs.filter(j=>j.status==='completed').length;$('#stat-model').textContent=state.settings.model;$('#pause').textContent=state.settings.paused?'Resume queue':'Pause queue';
 if(showArchived&&!jobs.length){const empty=node('div',undefined,'empty');empty.append(node('strong','Nothing archived.'),node('p','Archived jobs show up here.','muted'));container.append(empty);return;}
 if(!jobs.length&&all.length){const empty=node('div',undefined,'empty');empty.append(node('strong','No jobs here.'),node('p','Nothing matches this filter.','muted'));container.append(empty);return;}
 if(!jobs.length){const empty=node('div',undefined,'empty');empty.append(node('strong','Ready for your first story.'),node('p','Add a media file, or translate an existing SRT using local language packs.','muted'));container.append(empty);return;}
 for(const job of jobs){const card=node('article',undefined,'job');const head=node('div',undefined,'job-head');const text=node('div');
 if(selectMode){const pick=node('input');pick.type='checkbox';pick.className='job-pick';pick.checked=selected.has(job.id);pick.setAttribute('aria-label','Select '+(job.spec.name||job.spec.path||'job'));pick.onchange=()=>{pick.checked?selected.add(job.id):selected.delete(job.id);card.classList.toggle('picked',pick.checked);renderJobTools();};head.append(pick);card.classList.toggle('picked',pick.checked);}text.append(node('h3',job.spec.name||job.spec.path||[job.kind,job.spec.model||'',job.spec.source||'',job.spec.target||''].join(' ')),node('p',job.stage,'muted'));head.append(text,node('span',job.status,'pill '+job.status));card.append(head);
 if(['running','cancelling','pausing'].includes(job.status)){const progress=node('progress');progress.max=100;if(['subtitle','text','lyrics'].includes(job.kind))progress.value=job.progress;card.append(progress,node('p',['subtitle','text','lyrics'].includes(job.kind)?Math.round(job.progress)+'% · Cancellation stops the active worker.':'Download in progress. Large models can take several minutes.','small muted'));}
 if(job.error)card.append(node('p',job.error,'error-text'));const controls=node('div',undefined,'job-actions');
 if(['queued','running','cancelling','pausing','paused'].includes(job.status)){
  const extra=[];
  if(job.status==='running'&&job.kind==='subtitle')extra.push(action('Pause job',()=>api('/jobs/'+job.id+'/pause',{}),'quiet'));
  if(job.status==='paused')controls.append(action('Resume',()=>api('/jobs/'+job.id+'/resume',{})));
  if(['queued','paused'].includes(job.status)){
   if(job.status==='queued')extra.push(action('Pause job',()=>api('/jobs/'+job.id+'/pause',{}),'quiet'));
   for(const [label,direction]of[['Move up','up'],['Move down','down'],['Move to top','top']])extra.push(action(label,()=>api('/jobs/'+job.id+'/move',{direction}),'quiet'));
   controls.append(action('Run next',async()=>{await api('/jobs/'+job.id+'/run-next',{});toast('Priority set. A running video pauses at a checkpoint and resumes afterward. Resume the queue if paused.');}));
  }
  controls.append(action('Cancel',()=>api('/jobs/'+job.id+'/cancel',{}),'quiet'));moreMenu(controls,extra);
 }else{controls.append(action(job.status==='completed'?'Queue again':'Retry',()=>api('/jobs/'+job.id+'/retry',{}),'quiet'));
  if(job.kind==='lyrics')lyricsControls(job,controls);else for(const language of Object.keys(job.outputs)){controls.append(action('Preview '+language,()=>openEditor(job.id,language)));const link=node('a','Download '+language,'download-link');link.href='/api/jobs/'+job.id+'/download/'+encodeURIComponent(language);controls.append(link);}
  if(FINISHED.includes(job.status))moreMenu(controls,[showArchived?action('Restore',()=>api('/jobs/'+job.id+'/unarchive',{}),'quiet'):action('Archive',()=>api('/jobs/'+job.id+'/archive',{}),'quiet'),
   action('Remove',async()=>{if(okToRemove([job])){selected.delete(job.id);await api('/jobs/'+job.id+'/remove',{});}},'quiet')]);}
 card.append(controls);container.append(card);}}
function renderModels(){const container=$('#model-list');container.replaceChildren();const hw=state.hardware||{};const descriptions={tiny:'Lightest footprint. Useful for a quick first test.',base:'A small model for modest hardware.',small:'More capacity with a moderate footprint.',medium:'Recommended balance of accuracy and speed.','large-v3':'Largest option. Needs more memory and time.'};
 const anyInstalled=state.models.some(m=>m.installed);
 $('#getting-started').open=!anyInstalled&&!state.jobs.length;
 for(const model of state.models){const card=node('article',undefined,'panel model-card');const badge=model.installed?(hw.gpu_backend==='vulkan'?(model.gpu_installed?'INSTALLED · CPU + GPU':'INSTALLED · CPU ONLY'):'INSTALLED'):'AVAILABLE';card.append(node('span',badge,'eyebrow'),node('h2',model.name),node('p',descriptions[model.name],'muted'),node('p','Approx. download: '+({tiny:'75 MB',base:'145 MB',small:'465 MB',medium:'1.5 GB','large-v3':'3.1 GB'}[model.name])+'.','small muted'));const row=node('div',undefined,'job-actions');row.append(action(model.installed?'Remove model':'Download model',async()=>{if(model.installed&&!confirm('Remove this downloaded model? It can be downloaded again.'))return;await api('/assets',{kind:model.installed?'remove_model':'model',model:model.name});toast('Added to queue.');}));if(model.installed&&hw.gpu_backend==='vulkan'&&!model.gpu_installed)row.append(action('Add GPU model',async()=>{await api('/assets',{kind:'gpu_model',model:model.name});toast('GPU model download added to queue.');},'quiet'));card.append(row);container.append(card);}const sound=node('article',undefined,'panel model-card');sound.append(node('span',state.sound_model?'INSTALLED':'AVAILABLE','eyebrow'),node('h2','Sound effects'),node('p','Adds animal sound captions such as [Cat meowing] or [Dog barking] to English subtitles.','muted'),node('p','Approx. download: 91 MB (BSD-3-Clause).','small muted'));sound.append(action(state.sound_model?'Remove model':'Download model',async()=>{if(state.sound_model&&!confirm('Remove the sound effects model?'))return;await api('/assets',{kind:state.sound_model?'remove_sound_model':'sound_model'});toast('Added to queue.');}));container.append(sound);const cleanup=node('article',undefined,'panel model-card');cleanup.append(node('span',state.cleanup_model?'INSTALLED':'AVAILABLE','eyebrow'),node('h2','Dialogue cleanup'),node('p','Removes loud background noise before listening (videos only).','muted'),node('p','Approx. download: 8 MB (MIT / Apache-2.0).','small muted'));cleanup.append(action(state.cleanup_model?'Remove model':'Download model',async()=>{if(state.cleanup_model&&!confirm('Remove the dialogue cleanup model?'))return;await api('/assets',{kind:state.cleanup_model?'remove_cleanup_model':'cleanup_model'});toast('Added to queue.');}));container.append(cleanup);}
function renderPacks(){const filter=$('#pack-filter').value.toLocaleLowerCase();const list=$('#pack-list');list.replaceChildren();let count=0;for(const pack of state.catalog){if(![pack.name,pack.source,pack.target].join(' ').toLocaleLowerCase().includes(filter))continue;if(++count>150)break;const row=node('div',undefined,'file-row');row.append(node('span',pack.name+' ('+pack.source+' → '+pack.target+')'),action('Install',()=>api('/assets',{kind:'pack',source:pack.source,target:pack.target})));list.append(row);}if(!count)list.append(node('p',state.catalog.length?'No matching packs.':'Fetch the catalog to see available language pairs.','muted'));const installed=$('#installed-packs');installed.replaceChildren();for(const pack of state.packs){const row=node('div',undefined,'file-row');row.append(node('span',pack.name),action('Remove',async()=>{if(confirm('Remove this translation pack?'))await api('/assets',{kind:'remove_pack',source:pack.source,target:pack.target});},'quiet'));installed.append(row);}if(!state.packs.length)installed.append(node('p','No translation packs installed. Direct English translation does not need them.','muted'));}
// The choices for CPU threads: only what the container can use, with the suggested one marked.
function cpuChoices(cpu){return Array.from({length:cpu.available},(_,i)=>({value:i+1,label:(i+1)+(i+1===1?' thread':' threads')+(i+1===cpu.recommended?' (recommended)':'')}));}
function cpuNote(cpu,saved){const out=[cpu.limited?'Your server offers '+cpu.host+' threads, but this container is limited to '+cpu.available+'. To use more, remove or raise the --cpus number in the container\u2019s Extra Parameters in Unraid.':'This server offers '+cpu.available+(cpu.available===1?' thread.':' threads.')];
 if(saved>cpu.available)out.push('The saved choice of '+saved+' is more than that, so '+cpu.available+' is selected. Save settings to keep it.');return out.join(' ');}
function fillCpuThreads(cpu,saved){const select=$('#cpu-threads');select.replaceChildren(...cpuChoices(cpu).map(c=>{const o=node('option',c.label);o.value=c.value;return o;}));select.value=String(Math.min(saved,cpu.available));$('#cpu-note').textContent=cpuNote(cpu,saved);}
const MODE_SHORT={hybrid:'GPU + CPU',parallel:'2 Jobs (GPU + CPU)',gpu:'Graphics',cpu:'CPU'};
function renderHardware(hw,savedMode){
 if(!hw)return;
 $('#hw-summary').textContent=hw.gpu_ready?hw.gpu_reason:hw.gpu_reason;
 const list=$('#hw-list');list.replaceChildren();
 const cpuLi=node('li');cpuLi.append(node('strong','✓ Processor: '+(hw.cpu_name||'CPU'),'hw-ok'),node('span',hw.cpu.available+' of '+hw.cpu.host+' threads available (recommended: '+hw.cpu.recommended+')','small muted'));
 const gpuLi=node('li');gpuLi.append(node('strong',(hw.gpu_ready?'✓ Graphics: '+hw.gpu_name:'✕ Graphics: Not available'),hw.gpu_ready?'hw-ok':'hw-off'),node('span',hw.gpu_reason,'small muted'));
 list.append(cpuLi,gpuLi);
 const sel=$('#processing-mode');sel.replaceChildren();
 for(const m of hw.modes||[]){const o=node('option',m.label+(m.recommended?' (recommended)':'')+(m.available?'':' — needs graphics'));o.value=m.id;o.disabled=!m.available;sel.append(o);}
 sel.value=hw.gpu_ready?(savedMode||'hybrid'):'cpu';
 const picked=(hw.modes||[]).find(m=>m.id===sel.value);
 $('#mode-note').textContent=picked?picked.note:'';
 $('#hw-recommend-btn').hidden=!(hw.recommended_mode&&sel.value!==hw.recommended_mode);
 $('#hw-recommend-btn').onclick=()=>{sel.value=hw.recommended_mode;$('#cpu-threads').value=String(hw.cpu.recommended);$('#mode-note').textContent='Recommended hardware settings filled in — press Save settings below to apply.';};
}
function updateSubsSummary(){
 if(!state)return;
 const s=state.settings,hw=state.hardware||{};
 const mode=hw.gpu_ready?(MODE_SHORT[s.processing_mode]||'GPU + CPU'):'CPU ('+s.cpu_threads+'t)';
 const src=s.source_language==='auto'?'Auto':s.source_language.toUpperCase();
 const tgt=(s.target_languages||['en']).map(x=>x.toUpperCase()).join(', ');
 const m=s.model?s.model.charAt(0).toUpperCase()+s.model.slice(1):'Medium';
 $('#subs-summary').textContent=m+' · '+src+' → '+tgt+' · '+mode;
}
function loadSettings(){const s=state.settings;$('#setting-model').value=s.model;$('#speech-languages').replaceChildren();for(const [code,name] of Object.entries(state.languages)){const o=node('option',name);o.value=code;$('#speech-languages').append(o);}if(!state.languages[s.source_language]){const o=node('option',s.source_language);o.value=s.source_language;$('#speech-languages').append(o);}$('#source-language').value=s.source_language;$('#lyrics-language').value=s.lyrics_language;$('#target-languages').value=s.target_languages.join(', ');fillCpuThreads(state.cpu,s.cpu_threads);renderHardware(state.hardware,s.processing_mode);loadMonitorSettings();for(const [id,key]of[['direct-english','direct_english'],['prefer-existing','prefer_existing'],['sound-captions','sound_captions'],['clean-dialogue','clean_dialogue'],['lyrics-words','lyrics_words'],['lyrics-lrc-words','lyrics_lrc_words'],['lyrics-online','lyrics_online']])$('#'+id).checked=s[key];$('#media-mount').textContent='Media: '+state.media_root;$('#config-mount').textContent='App data: '+state.config_root;settingsLoaded=true;}
async function refresh(){if(refreshing)return;refreshing=true;try{state=await api('/state');if(showArchived)archivedJobs=(await api('/jobs/archived')).jobs;showApp();$('#version').textContent='v'+state.version;$('#instance-status').textContent=!state.media_available?'Media mount missing':!state.ffmpeg?'FFmpeg missing':state.settings.paused?'Queue paused':'Ready';renderJobs();renderModels();renderPacks();if(!settingsLoaded)loadSettings();updateSubsSummary();renderSrtTargets();if(typeof renderSideQueue==='function')renderSideQueue();}finally{refreshing=false;}}
$('#pause').onclick=async()=>{try{await api('/settings',{...state.settings,paused:!state.settings.paused});await refresh();}catch(e){toast(e.message);}};
$('#settings-form').onsubmit=async e=>{e.preventDefault();const settings={...state.settings,model:$('#setting-model').value,source_language:$('#source-language').value,lyrics_language:$('#lyrics-language').value.trim()||'auto',target_languages:$('#target-languages').value.split(',').map(x=>x.trim()).filter(Boolean),processing_mode:$('#processing-mode').value||'hybrid'};settings.cpu_threads=Number($('#cpu-threads').value);for(const [id,key]of[['direct-english','direct_english'],['prefer-existing','prefer_existing'],['sound-captions','sound_captions'],['clean-dialogue','clean_dialogue'],['lyrics-words','lyrics_words'],['lyrics-lrc-words','lyrics_lrc_words'],['lyrics-online','lyrics_online']])settings[key]=$('#'+id).checked;try{await api('/settings',settings);settingsLoaded=false;await refresh();toast('Settings saved.');}catch(error){toast(error.message);}};
// ----- Shared helpers for the Library, Library status and Queue pages -----
const langName=code=>state&&state.languages[code]?state.languages[code]+' ('+code+')':code;
const byName=(a,b)=>a.name.localeCompare(b.name,undefined,{numeric:true,sensitivity:'base'});
// ----- API key for other apps -----
function showApiKeys(info){const list=$('#api-key-list');list.replaceChildren();
 $('#api-key-state').textContent=info.keys.length?'':'No keys yet.';
 for(const k of info.keys){const row=node('div',undefined,'file-row'),text=node('div',undefined,'file-main');
  text.append(node('span',k.name,'file-name'),node('span',k.created?'Made '+new Date(k.created*1000).toLocaleDateString():'','small muted'));
  row.append(text,action('Delete',async()=>{if(!confirm('Delete the key "'+k.name+'"? The app using it can no longer ask for subtitles.'))return;showApiKeys(await api('/api-key/'+encodeURIComponent(k.id),undefined,'DELETE'));hideNewKey();},'quiet'));
  list.append(row);}}
function hideNewKey(){$('#api-key-new').hidden=true;$('#api-key-value').value='';}
async function loadApiKey(){showApiKeys(await api('/api-key'));}
$('#api-key-form').onsubmit=async e=>{e.preventDefault();try{const r=await api('/api-key',{name:$('#api-key-name').value});showApiKeys(r);$('#api-key-new-label').textContent='Your new key: '+r.name;$('#api-key-value').value=r.key;$('#api-key-new').hidden=false;$('#api-key-name').value='';$('#api-key-value').select();}catch(error){toast(error.message);}};
// Copies the shown text. A page on a plain http address (a home server) may not use the
// clipboard directly, so it falls back to copying the selected box the older way.
async function copyField(field){field.focus();field.select();
 try{if(navigator.clipboard&&window.isSecureContext){await navigator.clipboard.writeText(field.value);return true;}}catch{/* try the other way */}
 try{return document.execCommand('copy');}catch{return false;}}
$('#api-key-copy').onclick=async()=>toast(await copyField($('#api-key-value'))?'Key copied.':'It could not be copied for you. The key is selected: press Ctrl+C.');
$('#catalog-refresh').onclick=async()=>{try{await api('/assets',{kind:'catalog'});toast('Catalog refresh queued.');await refresh();}catch(e){toast(e.message);}};$('#pack-filter').oninput=()=>state&&renderPacks();
async function openEditor(id,language){const r=await fetch('/api/jobs/'+id+'/subtitles/'+encodeURIComponent(language),{credentials:'same-origin'});if(!r.ok)throw Error('Could not load subtitle preview');$('#subtitle-text').value=await r.text();editing={id,language};$('#editor').showModal();}
$('#save-subtitle').onclick=async()=>{try{await api('/jobs/'+editing.id+'/subtitles/'+encodeURIComponent(editing.language),{text:$('#subtitle-text').value});$('#editor').close();toast('Saved a new subtitle version.');await refresh();}catch(e){toast(e.message);}};
upgradeTips(document);
(async()=>{try{const auth=await api('/auth/state');if(auth.signed_in&&!auth.must_change){const initial=(location.hash||'').replace(/^#/,'');if(initial&&(titles[initial]||VIEW_ALIASES[initial]))view=initial;await refresh();chooseView(view);}else if(auth.setup_needed||!auth.signed_in||auth.must_change){location.replace('/signin');}}catch(e){try{const session=await api('/session');if(session.authenticated){await refresh();chooseView(view);}else showLogin();}catch(err){toast(err.message);}}})();
setInterval(()=>{if(state&&!document.hidden)refresh().catch(e=>toast(e.message));},3000);

$('#srt-file').onchange=()=>{if($('#srt-file').files.length)$('#srt-path').value='';};
function renderSrtTargets(){const select=$('#srt-target'),src=($('#srt-source').value||'').trim().toLowerCase(),list=(state.targets_by_source||{})[src]||[],keep=select.value;select.replaceChildren();for(const t of list){const o=node('option',t.name+' ('+t.code+')');o.value=t.code;select.append(o);}select.disabled=!list.length;if(!list.length){const o=node('option',src?'No installed translation targets for this source':'Enter the original language first');o.value='';select.append(o);}else select.value=list.some(t=>t.code===keep)?keep:list.some(t=>t.code==='en')?'en':list[0].code;}
$('#srt-source').addEventListener('input',renderSrtTargets);$('#srt-source').addEventListener('change',renderSrtTargets);
$('#srt-form').onsubmit=async event=>{event.preventDefault();try{const file=$('#srt-file').files[0];const selected=$('#srt-path').value.trim();if(!file&&!selected)throw Error('Upload or choose an SRT file.');if(!$('#srt-target').value)throw Error('No installed translation target for this source. Install packs in Language packs.');const body={source:$('#srt-source').value.trim(),targets:[$('#srt-target').value],video_path:$('#srt-video').value.trim()||null};if(file){if(file.size>2000000)throw Error('Choose an SRT smaller than 2 MB.');body.text=new TextDecoder('utf-8',{fatal:true}).decode(await file.arrayBuffer());body.filename=file.name;}else body.source_path=selected;await api('/subtitles',body);toast('Subtitle translation queued. No audio recognition needed.');chooseView('queue');await refresh();}catch(error){toast(error.message);}};
