"use strict";
const $=id=>document.getElementById(id);
const money=n=>new Intl.NumberFormat("ru-RU",{style:"currency",currency:"RUB",maximumFractionDigits:0}).format(n);
const esc=v=>String(v??"").replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
const CATS={GPU:"Видеокарты",CPU:"Процессоры",MB:"Материнские платы",RAM:"Память",SSD:"Накопители",PSU:"Блоки питания",COOL:"Охлаждение",CASE:"Корпуса"};
const state={page:"catalog",category:"",items:[],products:new Map(),cart:new Map(),write:null,read:null,raceReady:false,racing:false,busy:false};
async function api(url,data) {
  const options=data===undefined?{}:{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(data)};
  const response=await fetch(url,options);
  let result;
  try {result=await response.json()} catch {result={error:"Некорректный ответ сервера"}}
  if(!response.ok) throw new Error(result.error||("HTTP "+response.status));
  return result;
}
function notice(id,message,kind="") {
  const e=$(id);e.textContent=message;e.className="notice "+(kind||"");if(!message)e.classList.add("hidden");
}
function connect(ok){$("connection").textContent=ok?"Сервисы доступны":"Проверь запуск сервисов";$("connection-dot").className="connection-dot "+(ok?"ok":"fail")}
function categories(){
  $("categories").innerHTML=Object.entries({"":"Все",...CATS}).map(([id,name])=>
    '<button class="filter-btn '+(state.category===id?"active":"")+'" data-category="'+id+'">'+name+'</button>').join("");
}
async function loadCatalog(){
  const parameters=new URLSearchParams({category:state.category,q:$("search").value,sort:$("sort").value,in_stock:$("available").checked?"1":"0"});
  const data=await api("/api/query/catalog?"+parameters);
  state.items=data.items;
  data.items.forEach(p=>state.products.set(p.id,p));
  renderProducts();renderCart();
}
function renderProducts(){
  $("result-count").textContent="Найдено: "+state.items.length;
  $("products").innerHTML=state.items.map(p=>'<article class="product">'+
    '<div class="product-type" data-category="'+esc(p.category)+'"><b>'+esc(p.category)+'</b><span>'+esc(CATS[p.category]||p.spec)+'</span></div>'+
    '<div class="product-body"><div class="vendor">'+esc(p.brand)+'</div><div class="product-name">'+esc(p.name)+'</div>'+
    '<div class="rating">★ '+Number(p.rating).toFixed(1)+' · '+p.review_count+' оценок</div>'+
    '<div class="stock '+(p.stock?"":"out")+'">'+(p.stock?"● В наличии: "+p.stock+" шт.":"Нет в наличии")+'</div>'+
    '<div class="product-bottom"><span class="product-price">'+money(p.price)+'</span>'+
    '<button class="primary small-btn" data-add="'+p.id+'" '+(p.stock?"":"disabled")+'>В корзину</button></div></div></article>'
  ).join("")||'<div class="empty">Товары не найдены.</div>';
}
function renderCart(){
  let total=0,count=0;
  $("cart-items").innerHTML=[...state.cart].map(([id,qty])=>{
    const p=state.products.get(id);if(!p)return "";
    total+=p.price*qty;count+=qty;
    return '<div class="cart-line"><b>'+esc(p.name)+'</b><small>'+money(p.price*qty)+'</small><div class="quantity"><button aria-label="Уменьшить" data-minus="'+id+'">−</button><b>'+qty+'</b><button aria-label="Увеличить" data-plus="'+id+'">+</button></div></div>';
  }).join("")||'<div class="empty">Корзина пока пуста</div>';
  $("cart-total").textContent=money(total);$("cart-count").textContent=count;$("checkout").disabled=count===0||state.busy;
}
function add(id,delta){
  let quantity=(state.cart.get(id)||0)+delta;
  if(quantity>100)return;
  if(quantity<=0)state.cart.delete(id);else state.cart.set(id,quantity);
  renderCart();notice("checkout-message","");
}
async function loadOrders(){
  const data=await api("/api/query/orders");
  $("orders").innerHTML=data.items.slice(0,5).map(o=>'<div class="order-item"><span>Заказ №'+o.id+' · '+o.quantity+' шт.</span><b>'+money(o.total)+'</b></div>').join("")||'<p class="small-muted">Пока заказов нет.</p>';
}
async function checkout(){
  if(!state.cart.size)return;
  state.busy=true;renderCart();
  try {
    const order=await api("/api/commands/orders",{items:[...state.cart].map(([id,quantity])=>({id,quantity}))});
    state.cart.clear();notice("checkout-message","Заказ №"+order.order_id+" принят. Сумма: "+money(order.total)+".","success");
    await Promise.all([loadCatalog(),loadOrders()]);
  } catch(e){notice("checkout-message",e.message,"error")}
  finally{state.busy=false;renderCart()}
}
async function loadAdmin(){
  const data=await api("/api/demo/write");state.write=data;
  const previous=$("admin-product").value;
  $("admin-product").innerHTML=data.products.map(p=>'<option value="'+p.id+'">'+esc(p.name)+'</option>').join("");
  if(previous)$("admin-product").value=previous;
  $("admin-rows").innerHTML=data.products.map(p=>'<tr><td><b>'+esc(p.name)+'</b></td><td>'+money(p.price)+'</td><td>'+p.stock+' шт.</td></tr>').join("");
}
async function applyAdmin(){
  const button=$("apply-command");button.disabled=true;
  try{
    const id=Number($("admin-product").value),action=$("admin-action").value,value=Number($("admin-value").value);
    if($("admin-value").value==="")throw new Error("Введите значение");
    const result=await api("/api/commands/products/"+id+"/"+action,{value});
    notice("admin-message","Команда принята. Событие №"+result.event_id+" ("+result.event_type+").","success");
    await loadAdmin();
  }catch(e){notice("admin-message",e.message,"error")}
  finally{button.disabled=false}
}
function switchPage(page){
  if(!["catalog","admin","system"].includes(page))page="catalog";
  const changed=state.page!==page;state.page=page;
  if(changed)window.scrollTo(0,0);
  document.querySelectorAll(".page").forEach(el=>el.classList.toggle("hidden",el.id!==page));
  document.querySelectorAll("[data-nav]").forEach(el=>el.classList.toggle("selected",el.dataset.nav===page));
  if(location.hash!=="#"+page)location.hash=page;
  if(page==="catalog")refreshCatalog();
  if(page==="admin")loadAdmin().catch(e=>notice("admin-message",e.message,"error"));
  if(page==="system")refreshSystem().catch(e=>notice("race-message",e.message,"error"));
}
function statuses(){
  const w=state.write,r=state.read;if(!w||!r)return;
  $("total-events").textContent=w.total;$("pending-events").textContent=w.pending;$("processed-events").textContent=w.processed;
  $("projected-events").textContent=r.processed_count;
  $("worker-badge").className="pill "+(w.paused?"warn":"good");
  $("worker-badge").textContent=w.paused?"Worker на паузе":"Worker не на паузе";
  $("worker-node").classList.toggle("paused",w.paused);
  $("worker-toggle").textContent=w.paused?"Возобновить Worker":"Приостановить Worker";
  const wp=w.products.find(p=>p.id===1),rp=r.products.find(p=>p.id===1);
  $("race-write").textContent=wp?.stock??"—";$("race-read").textContent=rp?.stock??"—";
  $("order-status").textContent="Заказов: запись "+w.orders+", чтение "+r.orders;
  $("compare-rows").innerHTML=w.products.map(p=>{
    const q=r.products.find(x=>x.id===p.id);const same=q&&q.price===p.price&&q.stock===p.stock;
    return '<tr class="'+(same?"":"changed")+'"><td><b>'+esc(p.name)+'</b></td><td>'+money(p.price)+'</td><td>'+(q?money(q.price):"—")+'</td><td>'+p.stock+'</td><td>'+(q?.stock??"—")+'</td><td><span class="pill '+(same?"good":"warn")+'">'+(same?"Актуально":"Ожидает обновления")+'</span></td></tr>';
  }).join("");
  $("events").innerHTML=w.events.map(e=>'<tr><td>'+e.id+'</td><td><b>'+esc(e.event_type)+'</b></td><td>'+esc(w.products.find(p=>p.id===e.product_id)?.name||e.product_id)+'</td><td>'+new Date(e.created_at).toLocaleTimeString("ru-RU")+'</td><td><span class="pill '+(e.processed_at?"good":"warn")+'">'+(e.processed_at?"Обработано":"В очереди")+'</span></td></tr>').join("")||'<tr><td colspan="5" class="empty">Событий пока нет.</td></tr>';
}
async function refreshSystem(){
  [state.write,state.read]=await Promise.all([api("/api/demo/write"),api("/api/demo/read")]);statuses();connect(true);
}
async function setPaused(paused){await api("/api/demo/worker",{paused});await refreshSystem()}
async function waitFor(test,seconds=15){
  const deadline=Date.now()+seconds*1000;
  while(Date.now()<deadline){
    await refreshSystem();if(test())return;
    await new Promise(resolve=>setTimeout(resolve,300));
  }
  throw new Error("Worker не успел обработать события. Проверь его запуск.");
}
async function prepareRace(){
  $("prepare-race").disabled=true;$("run-race").disabled=true;state.raceReady=false;$("race-results").innerHTML="";
  try{
    notice("race-message","Восстанавливаем синхронизацию и устанавливаем остаток в 1 шт.");
    await setPaused(false);
    await api("/api/commands/products/1/set_stock",{value:1});
    await waitFor(()=>state.write.pending===0&&state.read.products.find(p=>p.id===1)?.stock===1);
    await setPaused(true);
    state.raceReady=true;$("run-race").disabled=false;
    notice("race-message","Обе модели показывают 1 шт. Worker приостановлен. Можно отправить два заказа.","success");
  }catch(e){notice("race-message",e.message,"error")}
  finally{$("prepare-race").disabled=false}
}
async function runRace(){
  if(!state.raceReady||state.racing)return;
  state.racing=true;$("run-race").disabled=true;state.raceReady=false;$("race-results").innerHTML="";
  try{
    const requests=[1,2].map(async buyer=>{
      try{
        const result=await api("/api/commands/orders",{items:[{id:1,quantity:1}]});
        return {buyer,success:true,text:"Заказ №"+result.order_id+" принят"};
      }catch(e){return {buyer,success:false,text:e.message}}
    });
    const results=await Promise.all(requests);
    $("race-results").innerHTML=results.map(r=>'<div class="result '+(r.success?"":"fail")+'"><b>Покупатель '+r.buyer+'</b> · '+esc(r.text)+'</div>').join("");
    const passed=results.filter(r=>r.success).length===1;
    notice("race-message",passed?"Ровно один заказ принят. Модель чтения пока показывает старый остаток.":"Неожиданный результат. Подготовь сценарий заново.",passed?"success":"error");
    await refreshSystem();
  }catch(e){notice("race-message",e.message,"error")}
  finally{state.racing=false}
}
async function resumeRace(){
  $("resume-race").disabled=true;
  try{await setPaused(false);await waitFor(()=>state.write.pending===0);notice("race-message","События обработаны. Модель чтения обновлена.","success")}
  catch(e){notice("race-message",e.message,"error")}
  finally{$("resume-race").disabled=false}
}
async function benchmark(){
  $("benchmark").disabled=true;$("benchmark-results").innerHTML='<p class="small-muted">Выполняются SQL-запросы…</p>';
  try{
    const b=await api("/api/demo/benchmark",{});
    const max=Math.max(b.normal.median,b.cqrs.median,0.001),format=n=>n.toLocaleString("ru-RU",{maximumFractionDigits:3})+" мс";
    $("benchmark-results").innerHTML='<p class="small-muted">'+esc(b.backend)+' · '+b.products.toLocaleString("ru-RU")+' товаров · '+b.reviews.toLocaleString("ru-RU")+' оценок</p>'+
      '<div class="bench-metrics"><div><span class="small-muted">Обычная · медиана</span><strong>'+format(b.normal.median)+'</strong><span class="small-muted">p95: '+format(b.normal.p95)+'</span></div><div><span class="small-muted">CQRS · медиана</span><strong>'+format(b.cqrs.median)+'</strong><span class="small-muted">p95: '+format(b.cqrs.p95)+'</span></div></div>'+
      '<div class="bar"><span style="width:'+Math.max(1,b.normal.median/max*100)+'%"></span></div><div class="bar cqrs"><span style="width:'+Math.max(1,b.cqrs.median/max*100)+'%"></span></div>'+
      '<span class="pill good">Результаты всех '+b.repetitions+' пар совпали</span><p class="small-muted">Замер на текущей машине; включает время SQL и получение строк, без сетевого HTTP.</p>';
  }catch(e){$("benchmark-results").textContent=e.message}
  finally{$("benchmark").disabled=false}
}
async function refreshCatalog(){
  try{await Promise.all([loadCatalog(),loadOrders()]);connect(true)}
  catch(e){connect(false);if(!state.items.length)$("products").textContent=e.message}
}
document.querySelectorAll("[data-nav]").forEach(b=>b.onclick=()=>switchPage(b.dataset.nav));
window.addEventListener("hashchange",()=>{const page=location.hash.slice(1)||"catalog";if(page!==state.page)switchPage(page)});
$("categories").onclick=e=>{const b=e.target.closest("[data-category]");if(b){state.category=b.dataset.category;categories();refreshCatalog()}};
let debounce;
$("search").oninput=()=>{clearTimeout(debounce);debounce=setTimeout(refreshCatalog,180)};
$("sort").onchange=refreshCatalog;$("available").onchange=refreshCatalog;
$("products").onclick=e=>{const b=e.target.closest("[data-add]");if(b)add(Number(b.dataset.add),1)};
$("cart-items").onclick=e=>{const b=e.target.closest("[data-minus],[data-plus]");if(b)add(Number(b.dataset.minus||b.dataset.plus),b.dataset.minus?-1:1)};
$("checkout").onclick=checkout;$("apply-command").onclick=applyAdmin;$("admin-refresh").onclick=()=>loadAdmin().catch(e=>notice("admin-message",e.message,"error"));
$("worker-toggle").onclick=async()=>{try{await setPaused(!state.write?.paused)}catch(e){notice("race-message",e.message,"error")}};
$("prepare-race").onclick=prepareRace;$("run-race").onclick=runRace;$("resume-race").onclick=resumeRace;$("benchmark").onclick=benchmark;
categories();renderCart();switchPage(location.hash.slice(1)||"catalog");
setInterval(async()=>{try{if(state.page==="catalog")await refreshCatalog();if(state.page==="system")await refreshSystem()}catch{connect(false)}},1600);
