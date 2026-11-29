// One-off live test on GitHub: real mirrors + real Telegram bot (sends ONE message).
const fs=require('fs'), cp=require('child_process');
const props={TELEGRAM_BOT_TOKEN:process.env.TELEGRAM_BOT_TOKEN,TELEGRAM_CHAT_ID:process.env.TELEGRAM_CHAT_ID};
global.PropertiesService={getScriptProperties:()=>({getProperty:k=>props[k]??null,setProperty:(k,v)=>props[k]=v,deleteProperty:k=>delete props[k]})};
global.UrlFetchApp={fetch:(url,o={})=>{
  const args=['-s','-L','-m','20','-o','/tmp/body','-w','%{http_code}','-A',(o.headers||{})['User-Agent']||'x'];
  if(o.method==='post') for(const [k,v] of Object.entries(o.payload)) args.push('--form-string',`${k}=${v}`);
  args.push(url);
  let code='000'; try{code=cp.execFileSync('curl',args).toString();}catch(e){}
  const body=fs.existsSync('/tmp/body')?fs.readFileSync('/tmp/body','utf8'):'';
  if(!url.includes('telegram')) console.log('mirror',url.split('/')[2],'http',code);
  else console.log('telegram http',code, code!=='200'?body:'');
  return {getResponseCode:()=>Number(code),getContentText:()=>body};}};
global.Utilities={formatDate:(d,tz,f)=>d.toLocaleString('en-IN',{timeZone:'Asia/Kolkata',day:'numeric',month:'short',hour:'numeric',minute:'2-digit'})};
eval(fs.readFileSync('x_to_telegram/RedboxToTelegram.gs','utf8'));
for (let i=0;i<3;i++){ const f=fetchFeed_(); console.log(f? `${f.mirror}: ${f.items.length} posts, newest ${newest_(f.items).date}`:'all failed'); }
const f=fetchFeed_();
sendTelegram_('🧪 <b>Test: Redbox X → Telegram</b> (one-time check, setup still to do)\n\n'+format_(newest_(f.items)));
