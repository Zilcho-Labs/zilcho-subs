// The Forge-style layout: folder cards with a status colour on the Library page, Hide
// completed, queuing whole folders, the numbers in the top bar and the queue beside the page.
// Uses $, node, api, toast, state and refresh from app.js, withLibrary/readPref/savePref and
// browse/libraryEntries/libraryList from the scripts loaded before it.

// ----- pure helpers -----
const several=(n,word,words)=>n.toLocaleString()+' '+(n===1?word:(words||word+'s'));
const FOLDER_STATES={purple:'All word-by-word',green:'All done',blue:'Some done',grey:'None yet',yellow:'Waiting in the queue',red:'A problem'};
const folderState=(f,counting)=>f?FOLDER_STATES[f.colour]:counting?'Counting…':'No videos or songs';
function folderNeed(f){
 if(!f)return'';
 if(f.failed)return several(f.failed,'file')+' failed';
 const videos=f.videos-f.videos_done,songs=f.songs-f.songs_done,out=[];
 if(videos)out.push(several(videos,'video')+(videos===1?' needs':' need')+' subtitles');
 if(songs)out.push(several(songs,'song')+(songs===1?' needs':' need')+' lyrics');
 if(!out.length&&f.songs&&f.songs_full<f.songs){const rest=f.songs-f.songs_full;return several(rest,'song')+(rest===1?' is':' are')+' not word-by-word yet';}
 return out.join(', ')||'Nothing to add';}
function folderCounts(f){
 if(!f)return'';
 const out=[];
 if(f.videos)out.push(several(f.videos,'video')+', '+f.videos_done.toLocaleString()+' done');
 if(f.songs)out.push(several(f.songs,'song')+', '+f.songs_done.toLocaleString()+' done'+(f.songs_done?', '+(f.songs_full||0).toLocaleString()+' word-by-word':''));
 return out.join(' · ');}
// A file with nothing left to add.
// mode 'full' (Hide completed and word-by-word): a song also needs word-by-word lyrics, or to be instrumental.
function fileDone(f,mode){const s=f.status;if(!s)return false;
 if(f.kind==='video')return s.subs.length>0&&!s.missing.length;
 if(f.kind!=='song')return false;
 return mode==='full'?!!(s.enhanced||s.instrumental):!!(s.lyrics||s.instrumental);}
// Hide completed has two ways: 'done' hides green and purple folders; 'full' hides purple folders and folders with
// only videos that are green (a movie or show folder cannot be word-by-word), but keeps a green folder that has music.
function folderHidden(f,mode){
 if(!mode||!f)return false;
 if(f.colour==='purple')return true;
 if(f.colour!=='green')return false;
 return mode==='done'||mode===true||!f.songs;}
function shownFolders(entries,data,hide,colourFilter){
 const folders=entries.filter(e=>{
  const c=data[e.path]?data[e.path].colour:'grey';
  if(hide&&folderHidden(data[e.path],hide))return false;
  if(colourFilter&&c!==colourFilter)return false;
  return true;
 });
 return{folders,hidden:entries.length-folders.length};}
function hiddenText(folders,files){
 const out=[];
 if(folders)out.push(several(folders,'completed folder'));
 if(files)out.push(several(files,'completed file'));
 return out.length?out.join(' and ')+' hidden':'';}
function confirmText(r){
 const out=[];
 if(r.videos)out.push('subtitles for '+several(r.videos,'video'));
 if(r.songs)out.push('lyrics for '+several(r.songs,'song'));
 return'Queue '+out.join(' and ')+'?'+(r.already?' ('+r.already+' already in the queue.)':'')+' Nothing that is already there is replaced.';}

// What the word-timing box says about the ticked folders, and how many songs Start would queue.
function wordsLines(r){
 const out=[],add=(n,text)=>{if(n)out.push(several(n,'song')+' '+text);};
 add(r.time,(r.time===1?'has':'have')+' line-by-line lyrics: '+(r.time===1?'it':'they')+' will be timed.');
 add(r.missing,(r.missing===1?'has':'have')+' no lyrics.');
 add(r.done,(r.done===1?'already has':'already have')+' word timing: left alone.');
 add(r.other,(r.other===1?'has':'have')+' lyrics without line times: left alone.');
 add(r.instrumental,(r.instrumental===1?'is':'are')+' instrumental: left alone.');
 add(r.already,(r.already===1?'is':'are')+' already in the queue.');
 return out;}
const wordsCount=(r,create)=>r.time+(create?r.missing:0);

// ----- the page -----
let folderData={},folderToken=0,hiddenFiles=0,folderPath=null,recountTimer=null,folderColourFilter='',selectingFolders=false;
const pickedFolders=new Set();
let hideDone=typeof readPref==='function'?(readPref('hideMode','')||(readPref('hideDone','')==='1'?'done':'')):'';   // '', 'done' or 'full'

const SVG='http://www.w3.org/2000/svg';
function folderIcon(){
 const make=(tag,attrs)=>{const e=document.createElementNS(SVG,tag);for(const k in attrs)e.setAttribute(k,attrs[k]);return e;};
 const svg=make('svg',{class:'folder-svg',viewBox:'0 0 96 80','aria-hidden':'true',focusable:'false'});
 svg.append(make('path',{d:'M6 14a8 8 0 0 1 8-8h22l9 10h37a8 8 0 0 1 8 8v8H6z',fill:'var(--folder-dark)'}),
  make('rect',{x:'4',y:'24',width:'88',height:'50',rx:'9',fill:'var(--folder)'}),
  make('rect',{x:'4',y:'24',width:'88',height:'14',rx:'7',fill:'#fff',opacity:'0.16'}));
 return svg;}
async function openFolder(path){libraryList.resetSearch();$('#browse-path').value=path;pickedFolders.clear();selectingFolders=false;await browse();}
function toggleFolderPick(path){if(pickedFolders.has(path))pickedFolders.delete(path);else pickedFolders.add(path);renderFolders();}
function folderCard(entry){
 const f=folderData[entry.path],counting=folderPath!==$('#browse-path').value.trim(),cls=f&&f.colour!=='grey'?'glow-'+f.colour:'grey';
 const isPicked=pickedFolders.has(entry.path);
 const card=node('div',undefined,'card '+cls+(isPicked?' selected':''));
 const open=node('button',undefined,'card-open');open.type='button';
 if(selectingFolders){
  open.setAttribute('aria-pressed',String(isPicked));
  open.setAttribute('aria-label',(isPicked?'Selected ':'Select ')+entry.name+'. '+folderState(f,counting)+'. '+folderNeed(f));
  open.onclick=()=>toggleFolderPick(entry.path);
  const check=node('span',isPicked?'✓':'','folder-check');check.setAttribute('aria-hidden','true');open.append(check);
 }else{
  const pick=node('label',undefined,'pick'),box=node('input');box.type='checkbox';box.checked=isPicked;box.setAttribute('aria-label','Select '+entry.name);
  box.onchange=()=>{box.checked?pickedFolders.add(entry.path):pickedFolders.delete(entry.path);card.classList.toggle('selected',box.checked);folderButtons();};
  pick.append(box);card.append(pick);
  open.setAttribute('aria-label','Open folder '+entry.name+'. '+folderState(f,counting)+'. '+folderNeed(f));
  open.onclick=()=>openFolder(entry.path).catch(e=>toast(e.message));
 }
 const info=node('span',undefined,'card-info'),status=node('span',undefined,'card-status');
 status.append(node('span',undefined,'dot '+cls),node('span',folderState(f,counting)));
 info.append(node('span',entry.name,'card-name'),status);
 if(f)info.append(node('span',folderNeed(f),'badge'+(f.colour==='green'||f.colour==='purple'?' none':f.failed?' bad':' need')),node('span',folderCounts(f),'card-meta'));
 if(f&&f.unchecked){const note=node('span','Not all checked','card-meta');note.title='Some videos here have not been looked inside yet. Open Library Status and check them.';info.append(note);}
 open.append(folderIcon(),info);card.append(open);return card;}
function updateSelectBarHeight(){
 const bar=$('#select-bar');
 if(typeof document!=='undefined'&&document.documentElement)
  document.documentElement.style.setProperty('--select-bar-h',bar&&!bar.hidden?(bar.offsetHeight||68)+'px':'0px');}
function folderButtons(){
 const n=pickedFolders.size;
 const bar=$('#select-bar');
 bar.hidden=!n;
 $('#select-count').textContent=several(n,'folder')+' selected';
 if(typeof document!=='undefined'&&document.body)document.body.classList.toggle('has-select-bar',n>0);
 updateSelectBarHeight();}
function renderCrumbs(){
 const box=$('#crumbs');box.replaceChildren();
 const parts=$('#browse-path').value.split('/').filter(Boolean);
 if(parts.length){const back=node('button','← Back','secondary');back.type='button';back.onclick=()=>openFolder(parts.slice(0,-1).join('/')).catch(e=>toast(e.message));box.append(back);}
 const crumb=(text,path,here)=>{const b=node('button',text,'crumb');b.type='button';if(here)b.setAttribute('aria-current','page');else b.onclick=()=>openFolder(path).catch(e=>toast(e.message));return b;};
 box.append(crumb('Library','',!parts.length));
 parts.forEach((part,i)=>box.append(node('span','›','sep'),crumb(part,parts.slice(0,i+1).join('/'),i===parts.length-1)));}
function renderFolders(){
 const searching=!!libraryList.query,entries=searching?[]:libraryEntries.filter(e=>e.kind==='folder');
 const hasFolders=entries.length>0,hasFiles=searching||libraryEntries.some(e=>e.kind!=='folder');
 if(!hasFolders)selectingFolders=false;
 const shown=shownFolders(entries,folderData,hideDone,folderColourFilter);
 const visible=new Set(shown.folders.map(e=>e.path));
 for(const path of [...pickedFolders])if(!visible.has(path))pickedFolders.delete(path);// hidden is never acted on
 $('#folder-section').hidden=searching;
 $('#folders-heading').hidden=!hasFolders;
 const selBtn=$('#folder-select-mode');selBtn.hidden=!hasFolders;selBtn.textContent=selectingFolders?'Done Selecting':'Select Folders';
 $('#folder-select-note').hidden=!hasFolders||!selectingFolders;
 $('#folder-all').hidden=!hasFolders;
 $('#folder-grid').hidden=!hasFolders;
 $('#files-heading').textContent=searching?'Search results':'Files';
 const fp=$('#files-panel');if(fp)fp.hidden=!hasFiles;
 $('#folder-grid').replaceChildren(...shown.folders.map(folderCard));
 const showEmpty=hasFolders?shown.folders.length===0:!hasFiles;
 $('#folders-empty').hidden=!showEmpty;
 $('#folders-empty').textContent=folderColourFilter?'No folders match the selected colour filter.':hasFolders?'Every folder here is completed and hidden.':'This folder has no videos, songs, or subfolders.';
 const note=hiddenText(folderColourFilter?0:shown.hidden,searching?0:hiddenFiles);$('#hidden-note').hidden=!note;$('#hidden-note').textContent=note;
 renderCrumbs();folderButtons();}
function showTotals(t){
 $('#top-videos').textContent=t.videos_done.toLocaleString()+' / '+t.videos.toLocaleString();
 $('#top-songs').textContent=t.songs_done.toLocaleString()+' / '+t.songs.toLocaleString();
 const vNeed=Math.max(0,t.videos-t.videos_done),sNeed=Math.max(0,t.songs-t.songs_done),total=vNeed+sNeed;
 $('#top-need').textContent=total.toLocaleString();
 const lbl=$('#top-need-label');
 if(lbl){lbl.textContent=!total?'all caught up':vNeed&&sNeed?'videos & songs need work':vNeed?(vNeed===1?'video needs subtitles':'videos need subtitles'):(sNeed===1?'song needs lyrics':'songs need lyrics');
  if(lbl.parentElement)lbl.parentElement.classList.toggle('all-done',!total);}}
async function loadFolders(refreshCounts){
 const token=++folderToken,path=$('#browse-path').value.trim();
 renderFolders();// the cards show at once; colours follow
 const data=await api(withLibrary('/library/folders?path='+encodeURIComponent(path)+(refreshCounts?'&refresh=true':'')));
 if(token!==folderToken)return;
 folderData=data.folders;folderPath=path;showTotals(data.totals);renderFolders();
 clearTimeout(recountTimer);// the counts shown are older ones: look again shortly
 if(data.updating)recountTimer=setTimeout(()=>loadFolders().catch(e=>toast(e.message)),4000);}
async function makeForFolders(){
 const paths=[...pickedFolders];if(!paths.length)return;
 const found=await api(withLibrary('/library/folders/queue'),{paths});
 if(!found.videos&&!found.songs){toast(found.already?'Everything missing there is already in the queue.':'Nothing is missing in those folders.');return;}
 if(!confirm(confirmText(found)))return;
 const done=await api(withLibrary('/library/folders/queue'),{paths,confirm:true});
 pickedFolders.clear();
 toast('Added '+several(done.queued,'job')+' to the queue.'+(done.left_out?' The queue is full: '+done.left_out.toLocaleString()+' did not fit. Run this again later.':''));
 await refresh();await loadFolders();}

async function wordsForFolders(){
 const paths=[...pickedFolders];if(!paths.length)return;
 const found=await api(withLibrary('/library/folders/words'),{paths});
 if(!found.time&&!found.missing){toast(found.already?'Those songs are already in the queue.':'No songs in those folders need word timing.');return;}
 const box=$('#words-create'),start=$('#words-start');
 const update=()=>{const n=wordsCount(found,box.checked);start.disabled=!n;start.textContent=n?'Start ('+several(n,'song')+')':'Start';};
 $('#words-title').textContent='Add word timing to '+several(paths.length,'folder');
 $('#words-lines').replaceChildren(...wordsLines(found).map(t=>node('li',t)));
 box.checked=false;box.disabled=!found.missing;
 $('#words-create-label').textContent=found.missing?'Also make lyrics for the '+several(found.missing,'song')+' with none':'No songs here are without lyrics';
 box.onchange=update;update();
 start.onclick=async()=>{start.disabled=true;
  try{const done=await api(withLibrary('/library/folders/words'),{paths,create:box.checked,confirm:true});
   $('#words-dialog').close();pickedFolders.clear();
   toast('Added '+several(done.queued,'job')+' to the queue.'+(done.left_out?' The queue is full: '+done.left_out.toLocaleString()+' did not fit. Run this again later.':''));
   await refresh();await loadFolders();}
  catch(e){toast(e.message);update();}};
 $('#words-dialog').showModal();}

// ----- the queue beside the page, and the queued number -----
const SIDE_ACTIVE=['running','cancelling','pausing','queued','paused'];
function renderSideQueue(){
 const active=state.jobs.filter(j=>SIDE_ACTIVE.includes(j.status)),list=$('#side-jobs');
 $('#top-queue').textContent=active.length.toLocaleString();
 $('#queue-toggle').textContent='Queue ('+active.length+')';
 const pill=$('#side-queue-count');if(pill){pill.textContent=String(active.length);pill.hidden=!active.length;}
 $('#side-pause').textContent=state.settings.paused?'Resume':'Pause';
 list.replaceChildren(...active.slice(0,6).map(job=>{const item=node('li',undefined,'side-job');
  const title=(job.spec.name||job.spec.path||job.kind).split('/').pop();
  item.append(node('strong',title));
  if(job.status==='running'){const bar=node('progress');bar.max=100;if(['subtitle','text','lyrics'].includes(job.kind))bar.value=job.progress;item.append(bar);}
  const foot=node('div',undefined,'side-job-foot');
  foot.append(node('span',job.status==='running'?job.stage:job.status==='paused'?'Paused':'Waiting','small muted'));
  const acts=node('div',undefined,'side-job-actions');
  if(job.status==='paused')acts.append(action('Resume',()=>api('/jobs/'+job.id+'/resume',{}),'secondary small'));
  if(['queued','paused'].includes(job.status)){const up=action('↑',()=>api('/jobs/'+job.id+'/move',{direction:'up'}),'quiet small');up.setAttribute('aria-label','Move '+title+' up');up.title='Move up';acts.append(up);}
  if(['queued','running','pausing','paused'].includes(job.status)){const cancel=action('Cancel',()=>api('/jobs/'+job.id+'/cancel',{}),'quiet small');cancel.setAttribute('aria-label','Cancel '+title);acts.append(cancel);}
  if(acts.childElementCount)foot.append(acts);
  item.append(foot);return item;}));
 $('#side-empty').hidden=active.length>0;
 $('#side-more').textContent=active.length>6?(active.length-6)+' more waiting. Open History for full controls.':'';}

function wireJumpToTop(){
 const btn=$('#jump-to-top');if(!btn)return;
 const update=()=>{
  btn.hidden=window.scrollY<=document.documentElement.clientHeight;
  updateSelectBarHeight();
 };
 btn.onclick=()=>{window.scrollTo({top:0,behavior:window.matchMedia&&window.matchMedia('(prefers-reduced-motion: reduce)').matches?'instant':'smooth'});};
 window.addEventListener('scroll',update,{passive:true});
 window.addEventListener('resize',update);
 update();}

if(typeof document!=='undefined'&&document.getElementById&&document.getElementById('folder-grid')){
 $('#hide-mode').value=hideDone;
 $('#hide-mode').onchange=()=>{hideDone=$('#hide-mode').value;savePref('hideMode',hideDone);savePref('hideDone','');libraryList.set([]);renderFolders();};
 $('#folder-make').onclick=()=>makeForFolders().catch(e=>toast(e.message));
 $('#folder-words').onclick=()=>wordsForFolders().catch(e=>toast(e.message));
 $('#folder-select-mode').onclick=()=>{selectingFolders=!selectingFolders;renderFolders();};
 $('#folder-all').onclick=()=>{const shown=shownFolders(libraryEntries.filter(x=>x.kind==='folder'),folderData,hideDone,folderColourFilter).folders;for(const e of shown)pickedFolders.add(e.path);renderFolders();};
 $('#folder-clear').onclick=()=>{pickedFolders.clear();selectingFolders=false;renderFolders();};
 $('#check-library').onclick=async()=>{const b=$('#check-library');b.disabled=true;try{await loadFolders(true);toast('Library counted again.');}catch(e){toast(e.message);}finally{b.disabled=false;}};
 $('#side-pause').onclick=()=>$('#pause').onclick();
 $('#queue-toggle').onclick=()=>{const open=$('#side-queue').classList.toggle('open');$('#queue-toggle').setAttribute('aria-expanded',String(open));document.body.classList.toggle('queue-open',open);};
 document.querySelectorAll('.legend-btn[data-status]').forEach(btn=>{btn.onclick=()=>{
  const want=btn.dataset.status;folderColourFilter=folderColourFilter===want?'':want;
  document.querySelectorAll('.legend-btn[data-status]').forEach(b=>b.setAttribute('aria-pressed',String(b.dataset.status===folderColourFilter)));
  renderFolders();};});
 const topSearch=$('#folder-search');
 if(topSearch){topSearch.oninput=()=>{const inner=$('#files .list-search');if(inner){inner.value=topSearch.value;inner.dispatchEvent(new Event('input'));}};}
 wireJumpToTop();}
