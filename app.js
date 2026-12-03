const DBKEY="jp-stock-lab-v1";
let db={rows:[],watch:[]};
const $=id=>document.getElementById(id);
const fmt=(v,d=2)=>Number.isFinite(v)?v.toLocaleString("ja-JP",{maximumFractionDigits:d}):"—";
function load(){try{db=JSON.parse(localStorage.getItem(DBKEY))||db}catch{}}
function save(){try{localStorage.setItem(DBKEY,JSON.stringify(db))}catch(e){$("status").textContent="データ量が多いため端末内保存の上限を超えました。現在の画面では分析できますが、再読込するとCSVの再取込が必要です。"}}
function norm(s){return String(s??"").trim().toLowerCase().replace(/[ _\-（）()]/g,"")}
function normCode(s){let c=String(s??"").replace(/\D/g,"");if(c.length===5&&c.endsWith("0"))c=c.slice(0,4);return c}
function pick(o,keys){for(const k of keys){const x=Object.keys(o).find(a=>norm(a)===norm(k));if(x!==undefined)return o[x]}return ""}
function parseCSV(text){
 const lines=text.replace(/^\uFEFF/,"").split(/\r?\n/).filter(x=>x.trim()); if(lines.length<2)return [];
 const delim=(lines[0].match(/\t/g)||[]).length>(lines[0].match(/,/g)||[]).length?"\t":",";
 const parseLine=line=>{let a=[],v="",q=false;for(let i=0;i<line.length;i++){let c=line[i];if(c==='"'){if(q&&line[i+1]==='"'){v+='"';i++}else q=!q}else if(c===delim&&!q){a.push(v);v=""}else v+=c}a.push(v);return a};
 const heads=parseLine(lines[0]).map(x=>x.trim());
 return lines.slice(1).flatMap(line=>{const a=parseLine(line),o={};heads.forEach((h,i)=>o[h]=a[i]);let date=pick(o,["Date","日付","年月日"]),code=pick(o,["Code","銘柄コード","コード","Local Code"]),open=pick(o,["Open","始値"]),high=pick(o,["High","高値"]),low=pick(o,["Low","安値"]),close=pick(o,["Close","終値"]),volume=pick(o,["Volume","出来高"]);
 const num=x=>Number(String(x).replace(/,/g,""));const r={date:String(date).slice(0,10).replaceAll("/","-"),code:normCode(code),open:num(open),high:num(high),low:num(low),close:num(close),volume:num(volume)};
 return r.date&&r.code&&[r.open,r.high,r.low,r.close].every(Number.isFinite)?[r]:[]});
}
function sma(a,n){return a.map((_,i)=>i+1<n?null:a.slice(i-n+1,i+1).reduce((s,x)=>s+x,0)/n)}
function ema(a,n){let out=[],k=2/(n+1),v=null;for(let i=0;i<a.length;i++){v=v===null?a[i]:a[i]*k+v*(1-k);out.push(i+1<n?null:v)}return out}
function atr(rows,n){let tr=rows.map((r,i)=>{if(i===0)return r.high-r.low;let p=rows[i-1].close;return Math.max(r.high-r.low,Math.abs(r.high-p),Math.abs(r.low-p))});let out=[],v=null;tr.forEach((x,i)=>{if(i===n-1)v=tr.slice(0,n).reduce((s,z)=>s+z,0)/n;else if(i>=n)v=(v*(n-1)+x)/n;out.push(i>=n-1?v:null)});return out}
function weekly(rows){let map=new Map();rows.forEach(r=>{let d=new Date(r.date+"T12:00:00");let day=(d.getDay()+6)%7;d.setDate(d.getDate()-day);let key=[d.getFullYear(),String(d.getMonth()+1).padStart(2,"0"),String(d.getDate()).padStart(2,"0")].join("-");let x=map.get(key);if(!x){x={date:key,open:r.open,high:r.high,low:r.low,close:r.close,volume:r.volume};map.set(key,x)}else{x.high=Math.max(x.high,r.high);x.low=Math.min(x.low,r.low);x.close=r.close;x.volume+=r.volume}});return [...map.values()].sort((a,b)=>a.date.localeCompare(b.date))}
function analyze(code){
 let rows=db.rows.filter(r=>r.code===code).sort((a,b)=>a.date.localeCompare(b.date));
 if(rows.length<25)throw Error("この銘柄のデータが25営業日未満です。移動平均・ATR計算には60営業日以上を推奨します。");
 let closes=rows.map(r=>r.close),s5=sma(closes,5),s20=sma(closes,20),s60=sma(closes,60),a14=atr(rows,14),a20=atr(rows,20),w=weekly(rows),we20=ema(w.map(x=>x.close),20),we40=ema(w.map(x=>x.close),40),i=rows.length-1,p=rows[i],prev=rows[i-1],volRatio=prev?.volume?p.volume/prev.volume:null;
 let wi=w.length-1,weekOK=w.length>=40&&we20[wi]!=null&&we40[wi]!=null&&we20[wi]>we40[wi]&&w[wi].close>we20[wi];
 let dailyOK=s20[i]!=null&&p.close>s20[i];
 let aReady=weekOK&&dailyOK;
 let bReady=prev&&p.close>prev.high&&volRatio!=null&&volRatio>=2;
 return {rows,p,prev,i,s5:s5[i],s20:s20[i],s60:s60[i],atr14:a14[i],atr20:a20[i],volRatio,w,weekOK,dailyOK,aReady,bReady,we20:we20[wi],we40:we40[wi]};
}
function metric(label,val){return `<div class="metric"><small>${label}</small><b>${val}</b></div>`}
function showAnalysis(code,name=""){
 const x=analyze(code),p=x.p;
 $("result").classList.remove("hidden");$("stockTitle").textContent=`${code} ${name}｜${p.date}`;
 $("metrics").innerHTML=[
 metric("終値",fmt(p.close)+"円"),metric("SMA 5",fmt(x.s5)+"円"),metric("SMA 20",fmt(x.s20)+"円"),metric("SMA 60",fmt(x.s60)+"円"),metric("ATR 14",fmt(x.atr14)+"円"),metric("ATR 20",fmt(x.atr20)+"円"),metric("出来高前日比",x.volRatio==null?"—":fmt(x.volRatio*100,1)+"%"),metric("週足本数",x.w.length+"週")
 ].join("");
 $("methodA").innerHTML=`<p>週足20EMA：${fmt(x.we20)}円／40EMA：${fmt(x.we40)}円</p><p>週足条件：${x.weekOK?'<b class="ok">確認できる範囲で成立</b>':'<b class="warn">未成立または週足データ不足</b>'}</p><p>終値が20日線上：${x.dailyOK?'<b class="ok">はい</b>':'<b class="warn">いいえ</b>'}</p><p>総合：${x.aReady?'<span class="tag">条件成立（検証対象）</span>':'<span class="tag">条件未成立</span>'}</p>`;
 $("methodB").innerHTML=`<p>終値が前日高値超え：${p.close>x.prev.high?"はい":"いいえ"}</p><p>出来高前日比：${x.volRatio==null?"—":fmt(x.volRatio,2)+"倍"}</p><p>${x.bReady?'<b class="ok">価格・出来高条件成立</b>':'<b class="warn">価格・出来高条件未成立</b>'}</p><small>決算サプライズ・市場予想超過のデータは未連携です。手法Bの完全判定ではありません。</small>`;
 const entry=p.close*.985,add=x.s20?x.s20*.99:null,stop=entry*.94,target=x.atr20?entry+x.atr20*1.5:null;
 $("scenario").innerHTML=[metric("仮想押し目水準（終値−1.5%）",fmt(entry)+"円"),metric("仮想追加水準（20日線−1%）",fmt(add)+"円"),metric("仮想リスク幅（−6%）",fmt(stop)+"円"),metric("ATR20×1.5の仮想幅",fmt(target)+"円")].join("");
 $("recentRows").innerHTML=x.rows.slice(-10).reverse().map(r=>`<tr><td>${r.date}</td><td>${fmt(r.open,0)}</td><td>${fmt(r.high,0)}</td><td>${fmt(r.low,0)}</td><td>${fmt(r.close,0)}</td><td>${fmt(r.volume,0)}</td><td>${fmt(x.rows.indexOf(r)>=19?atr(x.rows,20)[x.rows.indexOf(r)]:null)}</td></tr>`).join("");
 $("status").textContent=`${x.rows.length}営業日を分析しました。データ最終日：${p.date}`;
}
function renderWatch(){
 $("watchList").innerHTML=db.watch.map(w=>`<div class="row" style="padding:8px;border-bottom:1px solid var(--line)"><div><b>${w.code}</b> ${w.name||""}</div><button data-code="${w.code}" class="openWatch">分析</button><button data-del="${w.code}">削除</button></div>`).join("")||'<p class="muted">登録銘柄はありません。</p>';
 document.querySelectorAll(".openWatch").forEach(b=>b.onclick=()=>{let w=db.watch.find(x=>x.code===b.dataset.code);$("codeInput").value=w.code;$("nameInput").value=w.name||"";document.querySelector('[data-tab="dashboard"]').click();try{showAnalysis(w.code,w.name)}catch(e){$("status").textContent=e.message}});
 document.querySelectorAll("[data-del]").forEach(b=>b.onclick=()=>{db.watch=db.watch.filter(x=>x.code!==b.dataset.del);save();renderWatch()});
}
function tabs(){document.querySelectorAll(".tab").forEach(b=>b.onclick=()=>{document.querySelectorAll(".tab").forEach(x=>x.classList.remove("active"));b.classList.add("active");["dashboard","import","watch","help"].forEach(t=>$(t).classList.toggle("hidden",t!==b.dataset.tab))})}
async function readFiles(files){let all=[];for(const f of files){let text=await f.text();all.push(...parseCSV(text))}let m=new Map(db.rows.map(r=>[`${r.code}_${r.date}`,r]));all.forEach(r=>m.set(`${r.code}_${r.date}`,r));db.rows=[...m.values()].sort((a,b)=>a.code.localeCompare(b.code)||a.date.localeCompare(b.date));save();$("importStatus").textContent=`${all.length}行を読み込みました。合計 ${db.rows.length} 行、${new Set(db.rows.map(x=>x.code)).size} 銘柄です。`;renderWatch()}
$("csvFiles").addEventListener("change",e=>readFiles(e.target.files));
$("dropzone").addEventListener("dragover",e=>{e.preventDefault();e.currentTarget.style.borderColor="var(--green)"});
$("dropzone").addEventListener("drop",e=>{e.preventDefault();readFiles(e.dataTransfer.files)});
$("analyzeBtn").onclick=()=>{try{showAnalysis(normCode($("codeInput").value),$("nameInput").value)}catch(e){$("status").textContent=e.message;$("result").classList.add("hidden")}};
$("addWatch").onclick=()=>{let code=normCode($("watchCode").value),name=$("watchName").value.trim();if(!code)return;db.watch=db.watch.filter(x=>x.code!==code);db.watch.push({code,name});save();$("watchCode").value="";$("watchName").value="";renderWatch()};
$("scanAll").onclick=()=>{let codes=[...new Set(db.rows.map(x=>x.code))];let out=[];codes.forEach(code=>{try{let x=analyze(code);out.push({code,date:x.p.date,close:x.p.close,atr:x.atr20,a:x.aReady,b:x.bReady})}catch{}});$("scanResults").innerHTML=`<h3>読み込み済み ${out.length} 銘柄のスキャン</h3><div class="tablewrap"><table><tr><th>コード</th><th>日付</th><th>終値</th><th>ATR20</th><th>手法A</th><th>手法B*</th></tr>${out.map(x=>`<tr><td>${x.code}</td><td>${x.date}</td><td>${fmt(x.close)}</td><td>${fmt(x.atr)}</td><td>${x.a?'<span class="ok">成立</span>':'—'}</td><td>${x.b?'<span class="ok">価格・出来高条件</span>':'—'}</td></tr>`).join("")}</table></div><small>*手法Bは決算条件を含まない部分判定です。</small>`};
$("clearData").onclick=()=>{if(confirm("読み込んだ株価データを削除しますか？")){db.rows=[];save();$("importStatus").textContent="データを削除しました。";renderWatch()}};
load();tabs();renderWatch();
if("serviceWorker" in navigator)window.addEventListener("load",()=>navigator.serviceWorker.register("./sw.js").catch(()=>{}));
