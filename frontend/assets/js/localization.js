// Modified for the Brand Localization Workbench portfolio fork.
(function () {
  const nav = [
    {id:'overview',name:'本地化总览',icon:'▦'}, {id:'brand',name:'品牌记忆',icon:'◧'},
    {id:'research',name:'市场资料',icon:'◎'}, {id:'create',name:'本地化工坊',icon:'✦'},
    {id:'versions',name:'市场版本库',icon:'▤'}, {id:'workbench',name:'运营助手',icon:'◌'}, 
    {id:'radar',name:'内容雷达',icon:'◎'}, {id:'extraction',name:'内容提取',icon:'⇣'}, {id:'analysis',name:'内容拆解',icon:'⌘'},
    {id:'creation',name:'稿件工作区',icon:'▧'}, {id:'visuals',name:'视觉工厂',icon:'◈'},
    {id:'account',name:'账号运营',icon:'◉'}, {id:'plan',name:'内容计划',icon:'▦'}, {id:'channels',name:'渠道运营',icon:'⇄'},
    {id:'retro',name:'数据复盘',icon:'↻'}, {id:'growth',name:'经验规则',icon:'↗'}, {id:'packages',name:'资料中心',icon:'▣'}, {id:'settings',name:'系统设置',icon:'⚙'},
  ];
  const nativePages={workbench:PageWorkbench,profile:PageProfile,radar:PageRadar,extraction:PageExtraction,analysis:PageAnalysis,creation:PageCreation,visuals:PageVisualFactory,account:PageAccount,plan:PagePlan,channels:PageOverseasChannels,retro:PageRetro,growth:PageGrowth,packages:PagePackages,settings:PageOverseasSettings};
  window.navigateWorkbench=function(target){const url=new URL(target,location.href);if(url.origin!==location.origin){location.href=url.href;return;}history.pushState({},'',url);const p=url.hash.replace(/^#\//,'');window.__app?.go(p);};
  const app=Vue.createApp({
    components:{...Object.fromEntries(Object.entries(nativePages).map(([key,val])=>['Native'+key,val])),PlanModal,ErrorModal,TraceModal,RuleModal,SwitchModal,PublishModal},
    data(){return {nav,routeRevision:0,page:'overview',loading:true,busy:false,error:'',message:'',boot:{demo_mode:true,markets:[],languages:{}},brand:{name:'',facts:[],revision:0},brandForm:{},evidence:[],versions:[],source:'',audience:'',platform:'Instagram图文',selectedMarkets:['id','th','my'],languageMap:{id:'id',th:'th',my:'ms'},results:[],researchFilter:'all',versionFilter:'all',showEvidenceForm:false,evidenceForm:{market:'all',title:'',source:'',url:'',finding:'',limitation:'',date:'2026-12-07'},compareBatch:'',editing:null,editText:'',reviewed:false};},
    watch:{'store.runtime.demo_mode'(mode){this.boot.demo_mode=mode;}},
    computed:{
      nativeComponent(){return nativePages[this.page]?'Native'+this.page:null;},
      nativeRouteKey(){return this.page+':'+this.routeRevision;},
      nativeNote(){return ({visuals:'图片接口、本地模板、图文制作与历史记录均使用原有后端。本地化文案已接入稿件；外语字体和排版需人工确认。',radar:'添加自己的海外竞品主页。无 Key 时不抓取、不生成假作品和指标；IG 等平台手动记录，TT 可配置采集。',channels:'仅管理 Instagram、TikTok、Facebook、YouTube 的文案、排期与人工发布记录；自动发布未接入。',creation:'所有本地化稿件会同步到此项目库。此处保留原有通用创作工具；新本地化生成请使用本地化工坊。',settings:'沿用原版系统级 API 配置。真实服务需要有效 Key，保存和连通性依赖本机环境。'})[this.page]||'填写自己的品牌、账号、素材与实际运营记录。没有预置账号、案例或成绩；真实接口未进行付费验证。';},
      pageTitle(){return this.nav.find(n=>n.id===this.page)?.name||'本地化总览';},
      filteredEvidence(){return this.evidence.filter(e=>this.researchFilter==='all'||e.market==='all'||e.market===this.researchFilter);},
      filteredVersions(){return this.versions.filter(v=>this.versionFilter==='all'||v.market===this.versionFilter);},
      batches(){const seen=new Set();return this.versions.filter(v=>{if(seen.has(v.batch_id))return false;seen.add(v.batch_id);return true;}).map(v=>({id:v.batch_id,label:v.created_at.replace('T',' ')+' · '+v.batch_id}));},
      compareVersions(){const byMarket={};this.versions.filter(v=>v.batch_id===this.compareBatch).forEach(v=>{const key=v.market+':'+v.language;if(!byMarket[key]||v.version_no>byMarket[key].version_no)byMarket[key]=v;});return Object.values(byMarket).sort((a,b)=>a.market.localeCompare(b.market));},
    },
    methods:{
      go(p){this.page=this.nav.some(n=>n.id===p)?p:'overview';store.page=this.page;this.routeRevision++;location.hash='/'+this.page;window.scrollTo(0,0);},
      async openNativeFor(v,page){this.busy=true;this.error='';try{const links=await api.post('/api/localization/versions/'+v.id+'/connect',{});this.goWithQuery(page,page==='channels'?{campaign:links.campaign_id}:{project:links.project_id,draft:links.draft_version_id});}catch(e){this.fail(e);}finally{this.busy=false;}},
      goWithQuery(page,query){const url=new URL(location.href);url.search='';Object.entries(query||{}).forEach(([k,v])=>{if(v)url.searchParams.set(k,v);});url.hash='/'+page;history.pushState({},'',url);this.go(page);},
      notify(text){this.message=text;clearTimeout(this.toastTimer);this.toastTimer=setTimeout(()=>this.message='',4000);},
      fail(e){this.error=e.message||'操作失败，请检查本地服务。';},
      async load(){try{const [boot,evidence,versions]=await Promise.all([api.get('/api/localization/bootstrap'),api.get('/api/localization/evidence'),api.get('/api/localization/versions')]);this.boot=boot;store.runtime.demo_mode=boot.demo_mode;this.brand=boot.brand;this.evidence=evidence;this.versions=versions;this.source=boot.source;this.audience=boot.brand.audience;this.fillBrand();if(versions.length)this.compareBatch=versions[0].batch_id;}catch(e){this.fail(e);}finally{this.loading=false;}},
      fillBrand(){this.brandForm={...this.brand,factsText:this.brand.facts.join('\n'),voiceText:this.brand.voice.join('\n'),bannedText:this.brand.banned_words.join('\n')};},
      lines(t){return String(t||'').split('\n').map(x=>x.trim()).filter(Boolean);},
      async saveBrand(){this.busy=true;this.error='';try{const f=this.brandForm;this.brand=await api.put('/api/localization/brand',{name:f.name,product:f.product,positioning:f.positioning,audience:f.audience,facts:this.lines(f.factsText),voice:this.lines(f.voiceText),banned_words:this.lines(f.bannedText),boundaries:f.boundaries});this.fillBrand();this.audience=this.brand.audience;const b=await api.get('/api/localization/bootstrap');this.boot=b;this.source=b.source;this.notify('品牌记忆已同步到创作与视觉，原始素材已更新；旧版本快照不变。');}catch(e){this.fail(e);}finally{this.busy=false;}},
      marketName(mid){return mid==='all'?'通用资料':this.boot.markets.find(m=>m.id===mid)?.name||mid;},
      async saveEvidence(){this.busy=true;this.error='';try{const e=await api.post('/api/localization/evidence',this.evidenceForm);this.evidence.push(e);this.showEvidenceForm=false;this.evidenceForm={market:'all',title:'',source:'',url:'',finding:'',limitation:'',date:'2026-12-07'};this.notify('资料已保存，仍需人工核实原始来源。');}catch(e){this.fail(e);}finally{this.busy=false;}},
      async loadExample(){this.busy=true;try{await api.put('/api/localization/brand',{name:'远行 WAY（虚构示例）',product:'轻量通勤背包',positioning:'让日常通勤更有条理',facts:['容量 20L','配有独立电脑隔层','可调节肩带'],voice:['简洁友好','场景具体','不夸大承诺'],banned_words:['全网第一','百分百','永久'],boundaries:'不虚构认证、测试数据、价格、折扣或保证。',audience:'需要携带电脑与日常用品的通勤用户'});await this.load();this.notify('已载入虚构背包示例；没有添加账号或运营数据。');this.go('create');}catch(e){this.fail(e);}finally{this.busy=false;}},
      startDemo(){this.source=this.boot.source;this.audience=this.brand.audience;this.selectedMarkets=['id','th','my'];this.go('create');},
      startMarket(mid){this.selectedMarkets=[mid];this.go('create');},
      async generate(){this.busy=true;this.error='';this.results=[];try{const r=await api.post('/api/localization/generate',{expected_mode:this.boot.demo_mode?'demo':'real',source:this.source,markets:this.selectedMarkets,languages:this.languageMap,platform:this.platform,audience:this.audience});this.results=r.versions;this.versions=await api.get('/api/localization/versions');this.compareBatch=r.batch_id;this.notify(this.boot.demo_mode?'演示稿已根据输入组织并同步到稿件与计划，未调用外部 API。':'内容已生成，发布前仍需人工审核。');await this.$nextTick();this.$refs.resultsAnchor?.scrollIntoView({behavior:'smooth',block:'start'});}catch(e){this.fail(e);}finally{this.busy=false;}},
      openVersion(v){this.editing=JSON.parse(JSON.stringify(v));this.editText=v.result.content;this.reviewed=false;this.error='';},
      async saveVersion(){this.busy=true;this.error='';try{const v=await api.put('/api/localization/versions/'+this.editing.id,{content:this.editText,status:this.reviewed?'REVIEWED':'DRAFT'});this.versions=await api.get('/api/localization/versions');this.results=this.results.map(old=>old.market===v.market&&old.language===v.language?v:old);this.editing=null;this.notify('已检查并另存为 V'+v.version_no+'，原版本没有被覆盖。');}catch(e){this.fail(e);this.notify(e.message||'保存失败');}finally{this.busy=false;}},
      async copyText(text){try{await navigator.clipboard.writeText(text);this.notify('文案已复制。');}catch(e){this.notify('浏览器未允许剪贴板，请在编辑框中手动复制。');}},
      exportBatch(){const vs=this.compareVersions;const sections=['# 本地化内容批次\n\n批次：'+this.compareBatch+'\n\n注意：示例或模型生成均需人工审核，不能视作真实市场研究或效果验证。'];vs.forEach(v=>sections.push('## '+v.market_name+' / '+v.language_name+' / V'+v.version_no+'\n\n平台：'+v.platform+'\n\n来源模式：'+v.result.provider+'\n\n'+v.result.note+'\n\n### 文案\n\n'+v.result.content+'\n\n### 调整说明\n\n'+v.result.strategy+'\n\n'+v.result.changes.map(c=>'- '+c).join('\n')+'\n\n### 原始素材\n\n'+v.source_text));const blob=new Blob(['\ufeff'+sections.join('\n\n')],{type:'text/markdown;charset=utf-8'});const url=URL.createObjectURL(blob);const a=document.createElement('a');a.href=url;a.download=this.compareBatch+'.md';a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);},
    },
    async mounted(){const readRoute=()=>{const p=location.hash.replace(/^#\//,'');this.page=this.nav.some(n=>n.id===p)?p:'overview';store.page=this.page;};window.__app=this;readRoute();window.addEventListener('hashchange',readRoute);window.addEventListener('popstate',()=>{readRoute();this.routeRevision++;});window.addEventListener('focus',async()=>{try{const b=await api.get('/api/localization/bootstrap');this.boot=b;this.brand=b.brand;}catch(_){}});window.addEventListener('keydown',e=>{if(e.key==='Escape')this.editing=null;});await this.load();},
  });
  app.mixin({data(){return {store,bus};},methods:{toast:(m,t)=>window.toast(m,t),handleError:e=>window.handleError(e),refreshTopbar:()=>window.refreshTopbar()}});
  app.config.errorHandler=(error,instance,info)=>{console.error('Unified workbench error',error,info);window.__app?.fail(error);};
  app.mount('#localization-app');
})();
