'use strict';
/* FABRIX standalone demonstration. Browser localStorage is NOT authentication,
   authoritative checkout, reservation, payment, authorization or ML serving. */
(()=>{
const page=location.pathname.split('/').pop().replace('.html','');
const root=document.getElementById('app-root');
const KEY='fabrix2-demo-v6';
const get=(key,def)=>{try{const x=JSON.parse(localStorage.getItem(key));return x??def;}catch{return def;}};
const seed={user:null,addresses:[],orders:[],store:{name:'Your Handmade Studio',story:'',state:'Draft',notes:''},drafts:[],reports:[],reviews:[],notifications:[],adminStores:[],adminProducts:[],adminSellerOrders:[],sellerOrders:[],stats:null,personalization:false,consent:false};
let s={...seed,...get(KEY,{})};
if(window.FabrixAPI?.token()){
  try{
    const apiUser=JSON.parse(localStorage.getItem('fabrix-api-user')||'null');
    if(apiUser)s.user={...apiUser,name:apiUser.full_name,canShop:apiUser.can_shop,canSell:apiUser.can_sell};
  }catch{}
}
const ACCOUNT_STATES_KEY='fabrix-account-states-v1';
const scopedFields=['addresses','orders','store','drafts','reports','reviews','notifications','adminStores','adminProducts','adminSellerOrders','sellerOrders','stats','personalization','consent'];
const accountStates=()=>get(ACCOUNT_STATES_KEY,{});
function save(){
 localStorage.setItem(KEY,JSON.stringify(s));
 if(s.user?.email){let all=accountStates();all[s.user.email]=Object.fromEntries(scopedFields.map(k=>[k,s[k]]));localStorage.setItem(ACCOUNT_STATES_KEY,JSON.stringify(all));}
}
function switchToAccount(account,role){
 const saved=accountStates()[account.email]||{};
 s={...seed,...Object.fromEntries(scopedFields.map(k=>[k,saved[k]??seed[k]])),user:{name:account.name,email:account.email,canShop:true,canSell:!!account.canSell}};
 if(role==='artisan'&&account.canSell&&s.store.state==='Draft'&&!s.store.story.trim())s.store.notes='Complete your studio profile to request approval.';
 save();
}
async function signOut(){
 if(api())await api().logout().catch(()=>null);
 if(s.user?.email)save();
 s={...seed,user:null};
 localStorage.setItem(KEY,JSON.stringify(s));
 // Browser mock shopping state is intentionally cleared on account switch.
 localStorage.removeItem('fabrix-cart');
 localStorage.removeItem('fabrix-favorites');
 location.href='auth.html?mode=signin';
}

const cart=()=>get('fabrix-cart',{});
const setCart=v=>localStorage.setItem('fabrix-cart',JSON.stringify(v));
const fav=()=>get('fabrix-favorites',[]);
const $=id=>document.getElementById(id);
const money=n=>'$'+(Number(n)||0).toFixed(2);
const escape=x=>String(x??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const date=()=>new Date().toLocaleDateString('en-US',{year:'numeric',month:'short',day:'numeric'});
const uid=prefix=>prefix+'-'+Date.now().toString(36).toUpperCase()+'-'+Math.random().toString(36).slice(2,6).toUpperCase();
const api=()=>window.FabrixAPI?.enabled?window.FabrixAPI:null;
const apiRequest=(path,options={})=>{const client=api();if(!client)throw new Error('API unavailable');return client.request(path,options)};
const apiAddress=a=>({full_name:a.fullName,email:a.email,phone:a.phone||null,line1:a.street,line2:null,city:a.city,region:null,postal_code:a.postal,country:a.country||'US',is_default:false});
const syncFromAPI=()=>{if(window.FabrixAPI?.hydrated)Object.assign(s,window.FabrixAPI.hydrated)};
const sellerChildren=()=>api()?s.sellerOrders:s.orders.flatMap(o=>o.children);
const link=(href,label,secondary=false)=>`<a class="app-btn ${secondary?'outline':''}" href="${href}">${label}</a>`;
const status=x=>`<span class="app-status ${['Approved','Published','Delivered','Paid (demo)','Shipped'].includes(x)?'good':['Suspended','Changes Requested','Cancelled','Blocked'].includes(x)?'bad':''}">${escape(x)}</span>`;
const empty=(title,copy,href='products.html',label='Explore handmade')=>`<div class="app-panel app-empty"><h3>${title}</h3><p class="app-muted">${copy}</p>${link(href,label)}</div>`;
const notice=()=>api()?'<div class="app-note"><strong>API-backed demo:</strong> Identity, catalog, cart, checkout, orders, fulfillment and moderation use the local FastAPI service. Payments are sandbox-only.</div>':'<div class="app-note app-warning"><strong>Frontend demonstration:</strong> Data lives only in this browser. No real account authentication, payment, order placement, stock reservation, shipping request, or administrator authorization takes place.</div>';
const toast=message=>{const t=$('app-toast');if(!t)return;t.textContent=message;t.classList.remove('app-hidden');clearTimeout(toast.timer);toast.timer=setTimeout(()=>t.classList.add('app-hidden'),2800)};

function openConfirm(title,message,action){
 let dialog=document.getElementById('fabrix-confirm');
 if(!dialog){dialog=document.createElement('dialog');dialog.id='fabrix-confirm';dialog.className='app-confirm';document.body.append(dialog);}
 dialog.innerHTML=`<div class="app-panel"><div class="app-eyebrow">PLEASE CONFIRM</div><h2>${escape(title)}</h2><p class="app-muted">${escape(message)}</p><div class="app-actions"><button class="app-btn outline" id="confirm-keep">Keep as is</button><button class="app-btn danger" id="confirm-action">Confirm demo change</button></div></div>`;
 dialog.querySelector('#confirm-keep').onclick=()=>dialog.close();
 dialog.querySelector('#confirm-action').onclick=()=>{dialog.close();action()};
 dialog.showModal();
}

const validCart=()=>Object.entries(cart()).map(([id,qty])=>({product:products.find(p=>p.id===Number(id)),qty:Number(qty)})).filter(x=>x.product&&Number.isInteger(x.qty)&&x.qty>0&&x.qty<=x.product.stock);
const groups=items=>Object.groupBy?Object.groupBy(items,x=>x.product.maker):items.reduce((a,x)=>((a[x.product.maker]??=[]).push(x),a),{});
const rates={'Morrow Clay Studio':8,'Aster Metalworks':5,'Kindred Flame':6,'North Loop Knits':7,'Field Note Stitchery':7,'Thread & Timber':9};
const fee=items=>items.length?(rates[items[0].product.maker]??7):0; // illustrative per-seller shipping only
const cartTotals=items=>{let sellers=groups(items);return{items,subtotal:items.reduce((a,x)=>a+x.product.price*x.qty,0),shipping:Object.values(sellers).reduce((a,x)=>a+fee(x),0),sellers}};
const line=x=>`<div class="app-line"><a href="product.html?id=${x.product.id}" class="app-thumb" data-product-id="${x.product.id}" aria-label="View ${escape(x.product.name)}">✧</a><div><h3><a href="product.html?id=${x.product.id}">${escape(x.product.name)}</a></h3><small>${escape(x.product.maker)} · Qty ${x.qty}</small></div><strong>${money(x.product.price*x.qty)}</strong></div>`;
const userGuard=(next)=>{if(s.user)return false;location.href='auth.html?next='+encodeURIComponent(next);return true};
const notify=txt=>{s.notifications.unshift({message:txt,when:date()});s.notifications=s.notifications.slice(0,15);save()};
function initHeader(){
 document.querySelectorAll('#account-nav').forEach(n=>n.addEventListener('click',()=>location.href=s.user?'account.html':'auth.html'));
 document.querySelectorAll('#cart-nav').forEach(n=>n.addEventListener('click',()=>location.href='cart.html'));
 document.querySelectorAll('#favorites-nav').forEach(n=>n.addEventListener('click',()=>location.href='favorites.html'));
 document.querySelectorAll('#search-form').forEach(f=>f.addEventListener('submit',e=>{e.preventDefault();location.href='products.html?search='+encodeURIComponent(f.querySelector('input')?.value||'')}));
 $('menu-toggle')?.addEventListener('click',()=>{let n=$('category-nav');n?.classList.toggle('open');$('menu-toggle').setAttribute('aria-expanded',String(n?.classList.contains('open')))});
 document.querySelectorAll('#year').forEach(n=>n.textContent=new Date().getFullYear());
 const c=validCart().reduce((a,x)=>a+x.qty,0);document.querySelectorAll('#cart-count').forEach(n=>{n.textContent=c;n.classList.toggle('hidden',!c)});
 document.querySelectorAll('#favorite-count').forEach(n=>{n.textContent=fav().length;n.classList.toggle('hidden',!fav().length)});
 initRoleNavigation();
}
function initRoleNavigation(){
 const nav=document.querySelector('.nav-links');
 if(!nav)return;
 nav.querySelectorAll('[data-role-link]').forEach(link=>link.remove());
 const sellLink=nav.querySelector('.sell-link');
 if(sellLink)sellLink.hidden=false;
 const online=document.documentElement.dataset.fabrixApi==='online';
 if(!online||!s.user)return;
 const role=s.user.role;
 if(sellLink&&(role==='admin'||role==='artisan'))sellLink.remove();
 if(role==='admin'){
   const link=document.createElement('a');link.href='admin.html';link.textContent='Admin Dashboard';link.dataset.roleLink='admin';nav.insertBefore(link,nav.querySelector('.sell-link')||null);
 }else if(role==='artisan'){
   const link=document.createElement('a');link.href='seller.html';link.textContent='Artisan Workspace';link.dataset.roleLink='artisan';nav.insertBefore(link,nav.querySelector('.sell-link')||null);
 }
}
function checkout(){let items=validCart();if(!items.length){root.innerHTML=empty('Your bag is empty','Add a piece before starting checkout.','products.html','Browse pieces');return}
 const t=cartTotals(items);let address=s.addresses[0]||{};
 root.innerHTML=`<div class="app-steps"><strong>Bag</strong> → <strong>Details</strong> → <span>Demo confirmation</span></div><div class="app-grid"><div class="app-stack"><section class="app-panel"><h2>Shipping information</h2><form class="app-form" id="checkout-form"><div class="app-two"><label>Full name <input name="fullName" required minlength="2" maxlength="90" autocomplete="name" value="${escape(address.fullName||s.user?.name||'')}"></label><label>Contact email <input name="email" required type="email" autocomplete="email" value="${escape(address.email||s.user?.email||'')}"></label></div><label>Phone number <input name="phone" required inputmode="tel" maxlength="25" autocomplete="tel" value="${escape(address.phone||'')}"></label><label>Street address <input name="street" required maxlength="120" autocomplete="street-address" value="${escape(address.street||'')}"></label><div class="app-two"><label>City <input name="city" required maxlength="70" value="${escape(address.city||'')}"></label><label>Country <input name="country" required maxlength="70" value="${escape(address.country||'')}"></label></div><label>Postal code <input name="postal" required maxlength="15" value="${escape(address.postal||'')}"></label><label class="app-check"><input type="checkbox" name="saveAddress" checked>Save this address in this browser for later demos</label><div class="app-separator"></div><h2>Demo payment</h2><label class="app-check"><input type="radio" name="payment" value="sandbox" checked>Sandbox payment preview — no card or real charge</label><p class="app-muted app-mini">Never enter real payment-card information in this prototype. The real backend must verify payment results and reserve stock atomically.</p><button class="app-btn" type="submit">Simulate order review →</button></form></section></div><aside class="app-panel"><div class="app-eyebrow">ORDER REVIEW</div><h2>Your makers</h2>${Object.entries(t.sellers).map(([seller,v])=>`<h3>${escape(seller)}</h3>${v.map(line).join('')}<div class="app-row app-mini"><span>Illustrative seller shipping</span><strong>${money(fee(v))}</strong></div><div class="app-separator"></div>`).join('')}<div class="app-row"><span>Items</span><strong>${money(t.subtotal)}</strong></div><div class="app-row"><span>Shipping (demo)</span><strong>${money(t.shipping)}</strong></div><div class="app-separator"></div><div class="app-row"><strong>Total estimate</strong><strong class="app-total">${money(t.subtotal+t.shipping)}</strong></div><p class="app-footnote">Seller-specific shipping is estimated on the frontend. Server validation is required in production.</p></aside></div>${notice()}`;
  $('checkout-form').addEventListener('submit',async e=>{
    e.preventDefault();
    if(userGuard('checkout.html'))return;
    const f=new FormData(e.target);
    let address=Object.fromEntries(['fullName','email','phone','street','city','country','postal'].map(k=>[k,String(f.get(k)||'').trim()]));
    if(Object.values(address).some(x=>!x)){toast('Please fill in all shipping fields');return}
    let fresh=validCart();
    if(fresh.length!==items.length){toast('Cart quantities changed, please review again');render();return}
    if(api()){
      const key=sessionStorage.getItem('fabrix-checkout-key')||uid('PAY');
      sessionStorage.setItem('fabrix-checkout-key',key);
      try{
        const result=await api().checkout({address:apiAddress(address),payment_method:'sandbox',shipping_method:'standard',idempotency_key:key,items:fresh.map(x=>({product_id:x.product.id,quantity:x.qty}))});
        // Purchase events are created by the backend checkout transaction.
        // The browser must never submit trusted PURCHASE events.
        sessionStorage.removeItem('fabrix-checkout-key');
        await api().hydrate();
        syncFromAPI();
        setCart({});
        location.href='confirmation.html?id='+encodeURIComponent(result.id);
      }catch(err){toast(err.message||'Checkout failed. Please review your bag.')}
      return;
    }
    if(f.has('saveAddress'))s.addresses=[address,...s.addresses.filter(x=>x.street!==address.street) ].slice(0,5);
    let sum=cartTotals(fresh);let children=Object.entries(sum.sellers).map(([maker,lines])=>({id:uid('SELL'),maker,status:'Awaiting Processing',lines:lines.map(x=>({id:x.product.id,name:x.product.name,price:x.product.price,qty:x.qty})),shipping:fee(lines)}));let order={id:uid('DEMO'),owner:s.user.email,created:date(),address,subtotal:sum.subtotal,shipping:sum.shipping,total:sum.subtotal+sum.shipping,payment:'Paid (demo)',children};s.orders.unshift(order);save();setCart({});notify('Order '+order.id+' created in local demo mode');location.href='confirmation.html?id='+encodeURIComponent(order.id)
  })
}
function confirmation(){const id=new URLSearchParams(location.search).get('id');const o=s.orders.find(x=>x.id===id&&x.owner===s.user?.email);root.innerHTML=o?`<div class="app-wide app-panel"><div class="app-eyebrow">DEMO ORDER CONFIRMATION</div><h2>Thank you for discovering handmade.</h2><p class="app-muted">${api()?'Your order was recorded by the local backend with a sandbox payment. No external payment provider was contacted.':'A simulated order was saved to this browser. <strong>No real payment or order was sent.</strong>'}</p><div class="app-banner">Reference: <strong>${escape(o.id)}</strong> · ${o.children.length} seller order(s) · ${money(o.total)} ${api()?'total':'estimated total'}</div><p>Each maker's parcel appears separately in order tracking.</p><div class="app-actions">${link('order.html?id='+encodeURIComponent(o.id),'View order details')}${link('orders.html','My order history',true)}</div></div>${notice()}`:empty('No demo order found','Open your order history to view your saved demonstrations.','orders.html','View orders')}
function auth(){
 const params=new URLSearchParams(location.search), next=params.get('next');
 const safeNext=['checkout.html','account.html','orders.html','seller.html'].includes(next)?next:'account.html';
 const roles=['customer','artisan'];
 let mode=params.get('mode')==='register'?'register':'signin';
 let role=params.get('role')==='artisan'?'artisan':'customer';
 const ACCOUNTS_KEY='fabrix-demo-profiles-v1';
 const profiles=()=>get(ACCOUNTS_KEY,{});
 const heading=()=>mode==='signin'?'Welcome back.':'Make something meaningful.';
 function draw(){
   const existing=s.user;
   root.innerHTML=`<div class="identity-layout"><aside class="identity-story"><span class="eyebrow">A HOME FOR THE HANDMADE</span><h2>Made by people.<br><em>Found by you.</em></h2><p>Discover thoughtfully made objects, or share the pieces you create with people who value your craft.</p><div class="identity-story-note">✦ One FABRIX identity can shop and run an artisan studio.</div></aside><section class="identity-panel"><div class="app-eyebrow">FABRIX • LOCAL PREVIEW</div><h2>${heading()}</h2><p class="app-muted">Choose how you want to continue. Buyer and maker experiences use the same email and account.</p><div class="identity-mode" role="group" aria-label="Account action"><button type="button" class="${mode==='signin'?'active':''}" data-mode="signin" aria-pressed="${mode==='signin'}">Sign in</button><button type="button" class="${mode==='register'?'active':''}" data-mode="register" aria-pressed="${mode==='register'}">Create account</button></div><div class="identity-role-caption">I want to...</div><div class="identity-role-grid"><button type="button" class="identity-role ${role==='customer'?'active':''}" data-role="customer" aria-pressed="${role==='customer'}"><span class="identity-role-icon">♡</span><strong>Shop handmade</strong><small>Explore, save pieces and track your orders</small></button><button type="button" class="identity-role ${role==='artisan'?'active':''}" data-role="artisan" aria-pressed="${role==='artisan'}"><span class="identity-role-icon">✳</span><strong>Sell my craft</strong><small>Build your studio and manage your work</small></button></div><form id="identity-form" class="app-form identity-form">${mode==='register'?`<label>Full name<input name="name" autocomplete="name" required minlength="2" maxlength="80" placeholder="Your name" value="${escape(existing?.name||'')}"></label>`:''}<label>Email address<input name="email" autocomplete="email" type="email" required placeholder="you@example.com" value="${escape(existing?.email||'')}"></label><label>Password <input name="password" type="password" autocomplete="${mode==='register'?'new-password':'current-password'}" minlength="8" maxlength="72" placeholder="8+ characters for API accounts"></label>${mode==='register'&&role==='artisan'?`<div class="identity-artisan-note">Your artisan studio starts as a <strong>Draft</strong>. You can prepare listings immediately; selling requires Admin approval.</div><label>Studio name<input name="studioName" required minlength="2" maxlength="80" placeholder="Your handmade studio"></label><label>Tell us about your craft <textarea name="studioStory" required minlength="10" maxlength="800" rows="3" placeholder="Your materials, techniques and story"></textarea></label>`:''}${mode==='register'?`<label class="app-check"><input type="checkbox" name="consent">Use my permitted shopping activity for personalized discoveries (optional)</label>`:''}<button class="app-btn identity-submit" type="submit">${mode==='signin'?'Continue to my account':role==='artisan'?'Create account & studio draft':'Create customer account'} <span>→</span></button><p class="identity-disclaimer"><strong>Demo only:</strong> With the API running, this password is verified by the local backend; otherwise the browser-local profile is used. Never reuse a real password.</p></form>${existing?`<div class="identity-current">Current preview: <strong>${escape(existing.email)}</strong> · <button id="identity-logout" type="button">Sign out</button></div>`:''}</section></div>`;
   root.querySelectorAll('[data-mode]').forEach(btn=>btn.onclick=()=>{mode=btn.dataset.mode;draw()});
   root.querySelectorAll('[data-role]').forEach(btn=>btn.onclick=()=>{role=btn.dataset.role;draw()});
   $('identity-logout')?.addEventListener('click',signOut);
   $('identity-form').addEventListener('submit',async e=>{
      e.preventDefault();const data=new FormData(e.currentTarget);
      const email=String(data.get('email')||'').trim().toLowerCase();
      if(!email){toast('Enter an email address');return}
      const password=String(data.get('password')||'');
      if(api()){
        if(mode==='register'&&password.length<8){toast('Use a password of at least 8 characters');return}
        if(mode==='signin'&&!password){toast('Enter your password');return}
        try{
          if(mode==='register'){
            await api().register({email,password,full_name:String(data.get('name')||'').trim()||'FABRIX Customer',role:role==='artisan'?'artisan':'customer',studio_name:String(data.get('studioName')||'').trim()||null,studio_story:String(data.get('studioStory')||'').trim()||null,consent:data.has('consent'),personalization:data.has('consent')});
          }else{
            await api().login({email,password});
          }
          await api().migrateLocalState();
          await api().hydrate();
          syncFromAPI();
          location.href=role==='artisan'?'seller.html':safeNext;
        }catch(err){toast(err.message||'Sign-in failed. Check your email and password.')}
        return;
      }
      const people=profiles(); let account=people[email];
      if(mode==='register'){
        if(account){toast('This email already has a local demo profile. Choose Sign in.');return}
        account={name:String(data.get('name')||'').trim(),email,canShop:true,canSell:role==='artisan'};
        if(role==='artisan'){const all=accountStates();all[email]={...Object.fromEntries(scopedFields.map(k=>[k,seed[k]])),store:{name:String(data.get('studioName')||'').trim(),story:String(data.get('studioStory')||'').trim(),state:'Draft',notes:''},consent:data.has('consent'),personalization:data.has('consent')};localStorage.setItem(ACCOUNT_STATES_KEY,JSON.stringify(all));}
        if(role!=='artisan'){const all=accountStates();all[email]={...Object.fromEntries(scopedFields.map(k=>[k,seed[k]])),consent:data.has('consent'),personalization:data.has('consent')};localStorage.setItem(ACCOUNT_STATES_KEY,JSON.stringify(all));}
        people[email]=account;localStorage.setItem(ACCOUNTS_KEY,JSON.stringify(people));
      }else{
        if(!account){toast('No local demo profile found. Choose Create account first.');return}
        if(role==='artisan'&&!account.canSell){
          // Retain one identity: enable artisan draft capabilities without creating a second login.
          account.canSell=true;people[email]=account;localStorage.setItem(ACCOUNTS_KEY,JSON.stringify(people));
          const all=accountStates();all[email]={...(all[email]||{}),store:{name:'Your Handmade Studio',story:'',state:'Draft',notes:'Complete your studio profile to request approval.'}};localStorage.setItem(ACCOUNT_STATES_KEY,JSON.stringify(all));
        }
      }
      switchToAccount(account,role);
      location.href=role==='artisan'?'seller.html':safeNext;
   });
 }
 draw();
}
function account(){if(userGuard('account.html'))return;root.innerHTML=`<nav class="app-nav"><a href="account.html" aria-current="page">Profile</a><a href="orders.html">My orders</a><a href="favorites.html">Saved pieces</a><a href="seller.html">Artisan workspace</a><button class="app-btn outline" type="button" id="account-sign-out">Sign out ↗</button></nav><div class="app-grid"><div class="app-stack"><section class="app-panel"><h2>My profile</h2><form id="profile-form" class="app-form"><label>Display name<input name="name" value="${escape(s.user.name)}" required maxlength="80"></label><label>Account email (demo identifier)<input value="${escape(s.user.email)}" readonly></label><button class="app-btn" type="submit">Save profile</button></form></section><section class="app-panel"><div class="app-row"><h2>Saved addresses</h2><button class="app-btn outline" id="add-address">Add address</button></div><div id="addresses">${s.addresses.length?s.addresses.map((x,i)=>`<div class="app-row"><p>${escape(x.fullName)} · ${escape(x.street)}, ${escape(x.city)}, ${escape(x.country)}</p><button class="app-btn text" data-remove-address="${i}">Remove</button></div>`).join(''): '<p class="app-muted">No saved addresses yet.</p>'}</div><form id="address-form" class="app-form app-hidden"><div class="app-two"><label>Recipient <input name="fullName" required value="${escape(s.user.name)}"></label><label>Email <input type="email" name="email" required value="${escape(s.user.email)}"></label></div><label>Phone <input name="phone" required></label><label>Street <input name="street" required></label><div class="app-two"><label>City <input name="city" required></label><label>Country <input name="country" required></label></div><label>Postal code <input name="postal" required></label><button class="app-btn">Save address locally</button></form></section></div><div class="app-stack"><section class="app-panel soft"><h2>Shopping privacy</h2><label class="app-check"><input type="checkbox" id="consent" ${s.consent?'checked':''}>Allow permitted shopping activity to be stored</label><label class="app-check"><input type="checkbox" id="personalization" ${s.personalization?'checked':''}>Use permitted activity for personalized recommendations</label><p class="app-muted app-mini">With this switched off, only general discovery appears. No actual ML data is collected or sent to a service in this static build.</p><button class="app-btn outline" id="clear-preferences">Clear local shopping preferences</button></section><section class="app-panel"><h2>Updates</h2>${s.notifications.length?s.notifications.slice(0,5).map(n=>`<p class="app-muted app-mini">${escape(n.when)} · ${escape(n.message)}</p>`).join(''):'<p class="app-muted">No local notifications.</p>'}</section>${link('orders.html','View order history')}</div></div>${notice()}`;
  $('account-sign-out').onclick=signOut;
  $('profile-form').onsubmit=async e=>{
    e.preventDefault();
    const name=String(new FormData(e.target).get('name')||'').trim();
    if(api()){
      try{
        await apiRequest('/users/me',{method:'PATCH',body:{full_name:name}});
        await api().hydrate();syncFromAPI();toast('Profile saved');
      }catch(err){toast(err.message||'Profile could not be saved')}
      return;
    }
    s.user.name=name;(()=>{let people=get('fabrix-demo-profiles-v1',{});if(people[s.user.email]){people[s.user.email].name=s.user.name;localStorage.setItem('fabrix-demo-profiles-v1',JSON.stringify(people))}})();save();toast('Profile updated locally')
  };
  $('add-address').onclick=()=>$('address-form').classList.toggle('app-hidden');
  $('address-form').onsubmit=async e=>{
    e.preventDefault();
    const f=new FormData(e.target);
    const address=Object.fromEntries(['fullName','email','phone','street','city','country','postal'].map(k=>[k,String(f.get(k)||'').trim()]));
    if(api()){
      try{
        await apiRequest('/users/me/addresses',{method:'POST',body:apiAddress(address)});
        await api().hydrate();syncFromAPI();render();toast('Address saved');
      }catch(err){toast(err.message||'Address could not be saved')}
      return;
    }
    s.addresses.push(address);save();render()
  };
  root.querySelectorAll('[data-remove-address]').forEach(b=>b.onclick=async()=>{
    const index=Number(b.dataset.removeAddress);
    if(api()&&s.addresses[index]?.id){
      try{
        await apiRequest('/users/me/addresses/'+s.addresses[index].id,{method:'DELETE'});
        await api().hydrate();syncFromAPI();render();return;
      }catch(err){toast(err.message||'Address could not be removed');return}
    }
    s.addresses.splice(index,1);save();render()
  });
  const updateRecommendationPreference=async(field,checked)=>{
    const previous={consent:s.consent,personalization:s.personalization};s[field]=checked;
    if(api()){
      try{
        await apiRequest('/users/me',{method:'PATCH',body:{[field]:checked}});
        await api().hydrate();syncFromAPI();render();toast('Preference saved');
      }catch(err){s.consent=previous.consent;s.personalization=previous.personalization;render();toast(err.message||'Preference could not be saved')}
      return;
    }
    save();toast('Preference saved locally');
  };
  $('consent').onchange=e=>updateRecommendationPreference('consent',e.target.checked);
  $('personalization').onchange=e=>updateRecommendationPreference('personalization',e.target.checked);
  $('clear-preferences').onclick=async()=>{
    if(api()){
      try{
        await apiRequest('/users/me/recommendation-data',{method:'DELETE'});
        await api().hydrate();syncFromAPI();render();toast('Recommendation history cleared');
      }catch(err){toast(err.message||'Recommendation history could not be cleared')}
      return;
    }
    localStorage.removeItem('fabrix-favorites');s.personalization=false;s.consent=false;save();render();toast('Recommendation settings cleared locally')
  };
}
function orders(){if(userGuard('orders.html'))return;let data=s.orders.filter(x=>x.owner===s.user.email);root.innerHTML=`<nav class="app-nav"><a href="account.html">My account</a><a href="orders.html" aria-current="page">Order history</a><a href="favorites.html">Saved pieces</a></nav>${data.length?`<div class="app-stack">${data.map(o=>`<article class="app-panel"><div class="app-row"><div><div class="app-eyebrow">${escape(o.created)}</div><h3>${escape(o.id)}</h3><p class="app-muted">${o.children.length} maker(s) · ${money(o.total)} · Sandbox simulation</p></div>${link('order.html?id='+encodeURIComponent(o.id),'Track order')}</div>${o.children.map(c=>`<p class="app-row"><strong>${escape(c.maker)}</strong>${status(c.status)}</p>`).join('')}</article>`).join('')}</div>`:empty('No orders yet','Your local checkout previews will appear here.','products.html','Discover products')}${notice()}`}
function order(){if(userGuard('orders.html'))return;let o=s.orders.find(x=>x.id===new URLSearchParams(location.search).get('id')&&x.owner===s.user.email);if(!o){root.innerHTML=empty('Order not found','This order is not associated with your current local demo account.','orders.html','My orders');return}
 const states=o.children.map(x=>x.status);const parent=states.every(x=>x==='Delivered')?'Delivered':states.every(x=>x==='Cancelled')?'Cancelled':states.includes('Shipped')?'Partially shipped':states.includes('Processing')?'Processing':'Awaiting processing';
 root.innerHTML=`<div class="app-steps"><a href="orders.html">Orders</a> → <strong>${escape(o.id)}</strong></div><div class="app-grid"><div class="app-stack"><section class="app-panel"><div class="app-row"><div><div class="app-eyebrow">${escape(o.created)}</div><h2>Order overview</h2></div>${status(parent)}</div><p class="app-muted">One parent order with ${o.children.length} independently tracked seller order(s).</p>${o.children.map((c,i)=>`<div class="app-separator"></div><div class="app-row"><h3>${escape(c.maker)}</h3>${status(c.status)}</div>${c.lines.map(v=>line({product:{id:v.productId||v.id,name:v.name,maker:c.maker,price:v.price},qty:v.qty})).join('')}<div class="app-row"><span>Seller shipping (demo)</span><strong>${money(c.shipping)}</strong></div>${!['Shipped','Delivered','Cancelled'].includes(c.status)?`<button class="app-btn outline" data-cancel="${i}">Request demo cancellation</button>`:''}${c.status==='Delivered'?c.lines.map(l=>`<div class="app-row"><span>Review ${escape(l.name)}</span><button class="app-btn outline" data-review="${l.id}" data-child="${i}">Write review</button></div>`).join(''):''}`).join('')}</section></div><aside class="app-panel"><h2>Summary</h2><p class="app-row">Items <strong>${money(o.subtotal)}</strong></p><p class="app-row">Seller shipping <strong>${money(o.shipping)}</strong></p><div class="app-separator"></div><p class="app-row">Total <strong class="app-total">${money(o.total)}</strong></p><p class="app-muted app-mini">Delivery address: ${escape(o.address.street)}, ${escape(o.address.city)}</p><p class="app-muted app-mini">Payment: ${escape(o.payment)}</p></aside></div>${notice()}`;
  root.querySelectorAll('[data-cancel]').forEach(b=>b.onclick=()=>{
    const c=o.children[Number(b.dataset.cancel)];
    openConfirm('Cancel this seller order?',api()?'The local backend will cancel this seller order if it is still processing.':'This changes only the selected seller order in your local demo. No real cancellation or refund occurs.',async()=>{
      if(api()){
        try{
          await apiRequest('/orders/seller/'+encodeURIComponent(c.id)+'/cancel',{method:'POST'});
          await api().hydrate();syncFromAPI();render();return;
        }catch(err){toast(err.message||'Cancellation failed');return}
      }
      c.status='Cancelled';notify('Seller order '+c.id+' cancelled (demo)');save();render()
    })
  });
  root.querySelectorAll('[data-review]').forEach(b=>b.onclick=async()=>{
    const id=Number(b.dataset.review);
    const child=o.children[Number(b.dataset.child)];
    const key=o.id+':'+child.id+':'+id;
    if(s.reviews.some(r=>r.itemId===id||r.key===key)){toast('This delivered item was already reviewed');return}
    const rating=prompt('Rating (1–5):','5');if(rating===null)return;
    const n=Number(rating);if(!Number.isInteger(n)||n<1||n>5){toast('Choose a number from 1 to 5');return}
    const message=prompt('Write a short product review:','Thoughtfully made.');if(message===null)return;
    if(api()){
      try{
        await apiRequest('/reviews',{method:'POST',body:{order_item_id:id,rating:n,message:message.slice(0,300)}});
        await api().hydrate();syncFromAPI();render();toast('Review submitted');
      }catch(err){toast(err.message||'Review could not be submitted')}
      return;
    }
    s.reviews.push({key,productId:id,rating:n,message:message.slice(0,300),author:s.user.name});save();toast('Review saved locally')
  })
}
function seller(){
 if(userGuard('seller.html'))return;
 if(api()&&s.user?.role!=='artisan'){root.innerHTML=empty('Artisan access required','Create or sign in to an artisan account to access this workspace.','auth.html?mode=register&role=artisan','Become an artisan');return}
 const store=s.store||{name:'Your Handmade Studio',story:'',state:'Draft',notes:'',craft:'',location:''};
 const listings=s.drafts||[];const sellerOrders=s.sellerOrders||[];const reviews=s.sellerReviews||[];
 const published=listings.filter(x=>x.state==='Published').length, awaiting=sellerOrders.filter(x=>x.status==='Awaiting Processing').length, processing=sellerOrders.filter(x=>x.status==='Processing').length, shipped=sellerOrders.filter(x=>x.status==='Shipped').length, delivered=sellerOrders.filter(x=>x.status==='Delivered').length;
 const revenue=sellerOrders.reduce((sum,x)=>sum+Number(x.total||0),0);const lowStock=listings.filter(x=>Number(x.stock||0)-Number(x.reserved_stock||0)<=3);
 const productRows=listings.map(d=>`<article class="workspace-row"><div class="workspace-product"><img src="${escape(d.cloudinary_url||d.image||'')}" data-fallback="${escape(d.image||'')}" alt="${escape(d.name)}" width="72" height="72"><div><strong>${escape(d.name)}</strong><p class="app-muted app-mini">${money(d.price)} ? ${d.stock??0} stock ? ${d.reserved_stock??0} reserved ? ${status(d.state)}</p><p class="app-footnote">${escape(d.category||'Uncategorized')} ? ${escape(d.material||'Material unavailable')}</p></div></div><div class="app-actions"><button class="app-btn outline" data-edit-product="${d.id}">Edit</button>${d.state==='Draft'?`<button class="app-btn" data-publish="${d.id}" ${store.state!=='Approved'?'disabled':''}>Publish</button>`:''}${d.state==='Published'?`<button class="app-btn text" data-unpublish="${d.id}">Unpublish</button>`:''}</div></article>`).join('');
 const orderRows=sellerOrders.map(c=>`<article class="workspace-row"><div><strong>${escape(c.id)}</strong><p class="app-muted app-mini">${money(c.total)} ? ${status(c.status)} ? ${new Date(c.created_at||Date.now()).toLocaleDateString()}</p>${c.customerName?`<p class="app-footnote">Customer: ${escape(c.customerName)} ? Order ${escape(c.orderNumber||'')}</p>`:''}${(c.lines||[]).map(l=>`<p class="app-footnote">${escape(l.name)} ? ${l.qty}</p>`).join('')}</div><div class="app-actions">${c.status==='Awaiting Processing'?`<button class="app-btn outline" data-fulfill="${escape(c.id)}" data-next="Processing">Mark processing</button>`:''}${c.status==='Processing'?`<button class="app-btn" data-fulfill="${escape(c.id)}" data-next="Shipped">Mark shipped</button>`:''}</div></article>`).join('');
 const reviewRows=reviews.map(r=>`<article class="workspace-row"><div><strong>${escape(r.product_name||r.productName||'Product review')}</strong><p class="app-muted app-mini">${r.rating}/5 ? ${new Date(r.created_at).toLocaleDateString()} ? ${escape(r.author||'Customer')}</p><p class="app-footnote">${escape(r.message)}</p></div></article>`).join('');
 root.innerHTML=`${notice()}<div class="workspace-banner"><strong>Artisan workspace.</strong> Store access is available while your application is Draft, Pending, Changes Requested, Approved, or Suspended. Publishing and fulfillment remain restricted by server-side approval.</div><div class="workspace-kpis"><div class="app-kpi"><span class="app-eyebrow">STORE</span><strong>${escape(store.state)}</strong><small>${escape(store.name)}</small></div><div class="app-kpi"><span class="app-eyebrow">PRODUCTS</span><strong>${listings.length}</strong><small>${published} published</small></div><div class="app-kpi"><span class="app-eyebrow">ORDERS</span><strong>${sellerOrders.length}</strong><small>${awaiting} awaiting ? ${processing} processing</small></div><div class="app-kpi"><span class="app-eyebrow">SALES</span><strong>${money(revenue)}</strong><small>From seller-order records</small></div><div class="app-kpi"><span class="app-eyebrow">SHIPPING</span><strong>${shipped}</strong><small>${delivered} delivered</small></div><div class="app-kpi"><span class="app-eyebrow">LOW STOCK</span><strong>${lowStock.length}</strong><small>Available ? 3</small></div></div><nav class="workspace-tabs" aria-label="Artisan sections"><a href="#seller-store">Store profile</a><a href="#seller-products">Products</a><a href="#seller-inventory">Inventory</a><a href="#seller-orders">Orders</a><a href="#seller-reviews">Reviews</a><a href="#seller-notifications">Notifications</a></nav><div class="workspace-grid"><section class="app-panel" id="seller-store"><h2>Store profile & onboarding</h2><p class="app-muted">Current status: ${status(store.state)}. ${store.state==='Approved'?'Publishing is enabled.':store.state==='Suspended'?'Selling operations are suspended until Admin changes the status.':'Prepare your profile and submit it for Admin review.'}</p><form id="store-form" class="app-form"><label>Store name <input name="name" required maxlength="160" value="${escape(store.name)}"></label><label>Craft <input name="craft" maxlength="120" value="${escape(store.craft||'')}" placeholder="Ceramics, jewelry, textiles..."></label><label>Location <input name="location" maxlength="120" value="${escape(store.location||'')}"></label><label>Your story <textarea name="story" maxlength="4000" rows="5">${escape(store.story)}</textarea></label><div class="app-actions"><button class="app-btn">Save profile</button><button id="store-submit" type="button" class="app-btn outline" ${!['Draft','Changes Requested'].includes(store.state)?'disabled':''}>Submit for review</button></div></form><p class="app-footnote">${escape(store.notes||'No Admin feedback yet.')}</p></section><section class="app-panel" id="seller-products"><div class="workspace-heading"><div><h2>Product management</h2><p class="app-muted">Create drafts at any store state. Publishing requires an Approved store.</p></div><input class="app-input" id="seller-product-search" placeholder="Search my products" aria-label="Search my products"></div><form class="app-form" id="product-form"><div class="app-two"><label>Product name <input name="name" required maxlength="180"></label><label>Category <select name="category" required><option>Ceramics</option><option>Jewelry</option><option>Fiber & textile</option><option>Home objects</option></select></label></div><label>Description <textarea name="description" required maxlength="4000"></textarea></label><div class="app-two"><label>Material <input name="material" required maxlength="80"></label><label>Style <input name="style" maxlength="80"></label></div><div class="app-two"><label>Price (USD) <input name="price" type="number" min="0" step="0.01" required></label><label>Stock <input name="stock" type="number" min="0" step="1" required></label></div><label>Product image <input name="image" type="file" accept="image/jpeg,image/png,image/webp"></label><button class="app-btn">Create draft</button></form><div class="workspace-list" id="seller-product-list">${productRows||'<p class="app-muted">No products yet. Create your first draft above.</p>'}</div></section><section class="app-panel" id="seller-inventory"><h2>Inventory</h2><p class="app-muted">Reserved stock is controlled by checkout and reservation rules.</p><div class="workspace-list">${listings.map(d=>`<div class="workspace-row"><div><strong>${escape(d.name)}</strong><p class="app-mini">${d.stock??0} stock ? ${d.reserved_stock??0} reserved ? ${(d.stock??0)-(d.reserved_stock??0)} available</p></div><span class="app-status ${Number(d.stock||0)-Number(d.reserved_stock||0)<=3?'bad':'good'}">${Number(d.stock||0)-Number(d.reserved_stock||0)<=3?'Low stock':'Healthy'}</span></div>`).join('')||'<p class="app-muted">No inventory records.</p>'}</div></section><section class="app-panel" id="seller-orders"><div class="workspace-heading"><div><h2>Seller orders</h2><p class="app-muted">Only orders belonging to this authenticated artisan are shown. Delivered is Admin-controlled.</p></div><select class="app-input" id="seller-order-filter"><option value="">All statuses</option><option>Awaiting Processing</option><option>Processing</option><option>Shipped</option><option>Delivered</option></select></div><div class="workspace-list" id="seller-order-list">${orderRows||'<p class="app-muted">No seller orders yet.</p>'}</div></section><section class="app-panel" id="seller-reviews"><h2>Customer reviews</h2><p class="app-muted">Reviews are read-only here; moderation remains Admin-only.</p><div class="workspace-list">${reviewRows||'<p class="app-muted">No reviews for your products yet.</p>'}</div></section><section class="app-panel" id="seller-notifications"><h2>Notifications & activity</h2>${s.notifications?.length?s.notifications.slice(0,10).map(n=>`<div class="workspace-row"><div><strong>${escape(n.message)}</strong><p class="app-footnote">${escape(n.when||'')}</p></div></div>`).join(''):'<p class="app-muted">No notifications yet.</p>'}</section></div>`;
 const refresh=async message=>{if(api()){await api().hydrate();syncFromAPI();render();}if(message)toast(message)};
 $('store-form').onsubmit=async e=>{e.preventDefault();const f=new FormData(e.target);const payload={name:String(f.get('name')).trim(),story:String(f.get('story')).trim(),craft:String(f.get('craft')).trim()||'Handmade',location:String(f.get('location')).trim()||null};try{await apiRequest('/seller/store',{method:store.id?'PATCH':'POST',body:payload});await refresh('Store profile saved')}catch(err){toast(err.message||'Store profile could not be saved')}};
 $('store-submit').onclick=async()=>{try{await apiRequest('/seller/store/submit',{method:'POST'});await refresh('Store submitted for review')}catch(err){toast(err.message||'Store could not be submitted')}};
 $('product-form').onsubmit=async e=>{e.preventDefault();const f=new FormData(e.target);const payload={name:String(f.get('name')).trim(),description:String(f.get('description')).trim(),category:String(f.get('category')),material:String(f.get('material')).trim(),style:String(f.get('style')).trim()||null,price:Number(f.get('price')),stock:Number(f.get('stock')),status:'Draft'};try{const created=await apiRequest('/products',{method:'POST',body:payload});const file=f.get('image');if(file&&file.size){const body=new FormData();body.append('file',file);await apiRequest('/products/'+created.id+'/images',{method:'POST',body,headers:{}})}await refresh('Product draft created')}catch(err){toast(err.message||'Product draft could not be created')}};
 root.querySelectorAll('[data-edit-product]').forEach(b=>b.onclick=async()=>{const d=listings.find(x=>String(x.id)===b.dataset.editProduct);if(!d)return;const name=prompt('Product name:',d.name);if(name===null)return;const price=prompt('Price:',String(d.price));if(price===null)return;const stock=prompt('Stock quantity:',String(d.stock));if(stock===null)return;try{await apiRequest('/products/'+d.id,{method:'PATCH',body:{name:name.trim(),price:Number(price),stock:Number(stock)}});await refresh('Product updated')}catch(err){toast(err.message||'Product could not be updated')}});
 root.querySelectorAll('[data-publish],[data-unpublish]').forEach(b=>b.onclick=async()=>{const productId=b.dataset.publish||b.dataset.unpublish;try{await apiRequest('/products/'+productId,{method:'PATCH',body:{status:b.dataset.publish?'Published':'Unpublished'}});await refresh('Product status updated')}catch(err){toast(err.message||'Product status could not be updated')}});
 root.querySelectorAll('[data-fulfill]').forEach(b=>b.onclick=async()=>{try{await apiRequest('/orders/seller/'+encodeURIComponent(b.dataset.fulfill)+'/status?next_status='+encodeURIComponent(b.dataset.next),{method:'PATCH'});await refresh('Seller order updated')}catch(err){toast(err.message||'Order status could not be updated')}});
 $('seller-product-search').oninput=e=>root.querySelectorAll('#seller-product-list .workspace-row').forEach(row=>row.hidden=!row.textContent.toLowerCase().includes(e.target.value.toLowerCase()));$('seller-order-filter').onchange=e=>root.querySelectorAll('#seller-order-list .workspace-row').forEach(row=>row.hidden=Boolean(e.target.value&&!row.textContent.includes(e.target.value)));
}
function admin(){
 if(api()&&s.user?.role!=='admin'){root.innerHTML=empty('Admin access required','Sign in with a server-confirmed administrator account to use this workspace.','auth.html','Admin sign in');return}
 const stores=api()?(s.adminStores||[]):[s.store];
 const products=api()?(s.adminProducts||[]):(s.drafts||[]);
 const sellerOrders=api()?(s.adminSellerOrders||[]):sellerChildren();
 const parentOrders=api()?(s.adminOrders||[]):[];
 const reports=s.reports||[];
 const users=api()?(s.adminUsers||[]):[];
 const logs=api()?(s.auditLogs||[]):[];
 const stats=s.stats||{};
 const storeRows=stores.map((x,i)=>`<article class="workspace-row" data-store-row data-search="${escape([x.name,x.ownerName,x.ownerEmail,x.state].join(' '))}"><div><strong>${escape(x.name||'Unnamed studio')}</strong><p class="app-mini">${escape(x.ownerName||x.ownerEmail||'Owner unavailable')} ? Studio #${escape(x.id||'?')}</p><p class="app-muted app-mini">${status(x.state)} ${x.location?` ? ${escape(x.location)}`:''}</p><p class="app-muted app-mini">${escape(x.story||'No story submitted.')}</p>${x.notes?`<p class="app-footnote">Admin note: ${escape(x.notes)}</p>`:''}</div><div class="app-actions">${['Pending','Suspended'].includes(x.state)?`<button class="app-btn" data-store-id="${x.id}" data-store-decision="Approved">Approve</button>`:''}${['Pending','Draft','Suspended'].includes(x.state)?`<button class="app-btn outline" data-store-id="${x.id}" data-store-decision="Changes Requested">Request changes</button>`:''}${x.state==='Approved'?`<button class="app-btn danger" data-store-id="${x.id}" data-store-decision="Suspended">Suspend</button>`:''}</div></article>`).join('');
 const productRows=products.map((d,i)=>`<article class="workspace-row" data-product-row data-search="${escape([d.name,d.artisan,d.category,d.state].join(' '))}"><div class="workspace-product"><img src="${escape(d.cloudinary_url||d.image||'')}" data-fallback="${escape(d.image||'')}" alt="${escape(d.name)}" width="72" height="72"><div><strong>${escape(d.name)}</strong><p class="app-mini">${escape(d.artisan||'Unknown artisan')} ? ${escape(d.category||'Uncategorized')} ? ${money(d.price)}</p><p class="app-muted app-mini">${status(d.state)} ? ${d.stock??0} in stock ? ${(d.stock??0)-(d.reserved_stock??0)} available</p></div></div><button class="app-btn outline" data-product-id="${d.id}" data-product-next="${d.state==='Blocked'?'Unpublished':'Blocked'}">${d.state==='Blocked'?'Unblock':'Block'}</button></article>`).join('');
 const reportRows=reports.map(r=>`<article class="workspace-row"><div><strong>${escape(r.productName||'Reported review')}</strong><p class="app-muted app-mini">${escape(r.reviewerName||'Reviewer unavailable')} ? ${r.reviewRating?`${r.reviewRating}/5 ? `:''}${status(r.status)}</p><p class="app-muted app-mini">${escape(r.reviewMessage||'Review text unavailable')}</p><p class="app-footnote">Report: ${escape(r.reason)}</p></div><div class="app-actions"><button class="app-btn outline" data-report-id="${r.id}" data-report-decision="kept">Keep</button><button class="app-btn danger" data-report-id="${r.id}" data-report-decision="removed">Remove</button><button class="app-btn text" data-report-id="${r.id}" data-report-decision="dismissed">Dismiss</button></div></article>`).join('');
 const orderRows=parentOrders.map(o=>`<article class="workspace-row"><div><strong>${escape(o.order_number)}</strong><p class="app-muted app-mini">${escape(o.customer_name)} ? ${escape(o.customer_email)} ? ${money(o.total)} ? ${status(o.status)}</p><p class="app-footnote">${(o.seller_orders||[]).length} seller order(s) ? ${escape(o.payment_status||'Payment details unavailable')} ? Sandbox only</p>${(o.seller_orders||[]).map(c=>`<p class="app-mini"><strong>${escape(c.seller_order_number)}</strong> ? ${escape(c.seller_name)} ? ${status(c.status)} ? ${money(c.total)} ${c.status==='Shipped'?`<button class="app-btn text" data-deliver="${escape(c.seller_order_number)}">Confirm delivered</button>`:''}</p>`).join('')}</div></article>`).join('');
 const userRows=users.map(u=>`<article class="workspace-row"><div><strong>${escape(u.full_name)}</strong><p class="app-muted app-mini">${escape(u.email)} ? ${escape(u.role)} ? ${u.is_active?'Active':'Inactive'}</p><p class="app-footnote">${u.studio_name?`Studio: ${escape(u.studio_name)} ? `:''}Joined ${new Date(u.created_at).toLocaleDateString()}</p></div></article>`).join('');
 const logRows=logs.map(l=>`<article class="workspace-row"><div><strong>${escape(l.action)}</strong><p class="app-muted app-mini">Actor #${escape(l.actor_id??'system')} ? ${escape(l.target_type||'?')} ${escape(l.target_id||'')} ? ${new Date(l.created_at).toLocaleString()}</p>${l.reason?`<p class="app-footnote">${escape(l.reason)}</p>`:''}</div></article>`).join('');
 root.innerHTML=`${notice()}<div class="workspace-banner"><strong>Server-authorized admin workspace.</strong> Every management action is validated by the API and important lifecycle changes are audited. Payments shown here are sandbox records only.</div><div class="workspace-kpis"><div class="app-kpi"><span class="app-eyebrow">USERS</span><strong>${stats.users??'?'}</strong></div><div class="app-kpi"><span class="app-eyebrow">PRODUCTS</span><strong>${stats.products??'?'}</strong><small>${stats.published_products??'?'} published</small></div><div class="app-kpi"><span class="app-eyebrow">ORDERS</span><strong>${stats.orders??'?'}</strong></div><div class="app-kpi"><span class="app-eyebrow">REVENUE</span><strong>${stats.revenue==null?'?':money(stats.revenue)}</strong><small>Sandbox order records</small></div><div class="app-kpi"><span class="app-eyebrow">PENDING STORES</span><strong>${stats.pending_stores??'?'}</strong></div><div class="app-kpi"><span class="app-eyebrow">REPORTS</span><strong>${stats.pending_reports??reports.length}</strong></div></div><nav class="workspace-tabs" aria-label="Admin sections"><a href="#admin-stores">Stores</a><a href="#admin-products">Products</a><a href="#admin-orders">Orders</a><a href="#admin-reports">Reports</a><a href="#admin-users">Users</a><a href="#admin-audit">Audit</a><a href="#admin-maintenance">Maintenance</a></nav><div class="workspace-grid"><section class="app-panel" id="admin-stores"><div class="workspace-heading"><div><h2>Store applications</h2><p class="app-muted">All stores are shown; lifecycle transitions remain backend-authoritative.</p></div><div class="app-actions"><input class="app-input workspace-filter" data-filter-target="store-row" placeholder="Search name or owner" aria-label="Search stores"><select class="app-input workspace-state-filter" data-filter-target="store-row" aria-label="Filter stores"><option value="">All states</option><option>Draft</option><option>Pending</option><option>Changes Requested</option><option>Approved</option><option>Suspended</option></select></div></div><div class="workspace-list">${storeRows||'<p class="app-muted">No store applications found.</p>'}</div></section><section class="app-panel" id="admin-products"><div class="workspace-heading"><div><h2>Product moderation</h2><p class="app-muted">Moderation changes status only; product content is not silently changed.</p></div><div class="app-actions"><input class="app-input workspace-filter" data-filter-target="product-row" placeholder="Search product, artisan, category" aria-label="Search products"><select class="app-input workspace-state-filter" data-filter-target="product-row" aria-label="Filter products"><option value="">All statuses</option><option>Draft</option><option>Published</option><option>Unpublished</option><option>Blocked</option></select></div></div><div class="workspace-list">${productRows||'<p class="app-muted">No products found.</p>'}</div></section><section class="app-panel" id="admin-orders"><div class="workspace-heading"><div><h2>Orders & fulfillment</h2><p class="app-muted">Parent status is derived from seller-order states.</p></div><input class="app-input" id="admin-order-search" placeholder="Search order or customer" aria-label="Search orders"></div><div class="workspace-list">${orderRows||'<p class="app-muted">No orders recorded.</p>'}</div></section><section class="app-panel" id="admin-reports"><h2>Review reports</h2><p class="app-muted">Destructive review removal requires confirmation and is audited.</p><div class="workspace-list">${reportRows||'<p class="app-muted">No pending reports.</p>'}</div></section><section class="app-panel" id="admin-users"><div class="workspace-heading"><div><h2>User directory</h2><p class="app-muted">Read-only directory. Passwords, hashes, and role-promotion controls are never exposed.</p></div><input class="app-input" id="admin-user-search" placeholder="Search users" aria-label="Search users"></div><div class="workspace-list">${userRows||'<p class="app-muted">No users found.</p>'}</div></section><section class="app-panel" id="admin-audit"><h2>Audit log</h2><p class="app-muted">Read-only operational history with safe metadata.</p><div class="workspace-list">${logRows||'<p class="app-muted">No audit events recorded.</p>'}</div></section><section class="app-panel" id="admin-maintenance"><h2>System maintenance</h2><p class="app-muted">Maintenance tools are explicit and never run automatically.</p><div class="workspace-maintenance"><div><strong>Upload cleanup</strong><p class="app-mini">Preview orphaned local uploads before any deletion.</p><button class="app-btn outline" id="upload-cleanup-preview">Preview cleanup</button></div><div><strong>Recommendation snapshot</strong><p class="app-mini">Create a read-only dataset snapshot without changing recommendation scoring.</p><button class="app-btn outline" id="recommendation-snapshot">Create snapshot</button></div></div><pre class="workspace-output app-hidden" id="maintenance-output"></pre></section></div>`;
 const refresh=async message=>{if(api()){await api().hydrate();syncFromAPI();render();}if(message)toast(message)};
 root.querySelectorAll('[data-store-decision]').forEach(b=>b.onclick=async()=>{const reason=prompt('Decision reason (required):','');if(!reason?.trim())return;try{await apiRequest('/admin/stores/'+b.dataset.storeId,{method:'PATCH',body:{decision:b.dataset.storeDecision,reason:reason.trim()}});await refresh('Store decision saved');}catch(err){toast(err.message||'Store decision failed')}});
 root.querySelectorAll('[data-product-next]').forEach(b=>b.onclick=async()=>{try{await apiRequest('/products/'+b.dataset.productId,{method:'PATCH',body:{status:b.dataset.productNext}});await refresh('Product moderation status saved');}catch(err){toast(err.message||'Product moderation failed')}});
 root.querySelectorAll('[data-report-decision]').forEach(b=>b.onclick=()=>{const destructive=b.dataset.reportDecision==='removed';const run=async()=>{try{await apiRequest('/admin/reviews/reports/'+b.dataset.reportId+'?decision='+b.dataset.reportDecision,{method:'PATCH'});await refresh('Review report resolved');}catch(err){toast(err.message||'Report decision failed')}};if(destructive)openConfirm('Remove this review?','This is an audited moderation action and cannot be undone from this screen.',run);else run()});
 root.querySelectorAll('[data-deliver]').forEach(b=>b.onclick=async()=>{try{await apiRequest('/orders/seller/'+encodeURIComponent(b.dataset.deliver)+'/status?next_status=Delivered',{method:'PATCH'});await refresh('Delivery confirmed');}catch(err){toast(err.message||'Delivery confirmation failed')}});
 const applyFilter=event=>{const control=event.currentTarget,target=control.dataset.filterTarget,needle=(control.value||'').toLowerCase();document.querySelectorAll('[data-'+target+']').forEach(row=>{const state=(row.querySelector('.status-badge')?.textContent||row.dataset.search||'').toLowerCase();row.hidden=Boolean(needle&&!row.dataset.search.toLowerCase().includes(needle))})};
 root.querySelectorAll('.workspace-filter').forEach(x=>x.oninput=applyFilter);root.querySelectorAll('.workspace-state-filter').forEach(x=>x.onchange=event=>{const target=event.currentTarget.dataset.filterTarget,needle=event.currentTarget.value.toLowerCase();root.querySelectorAll('[data-'+target+']').forEach(row=>{row.hidden=Boolean(needle&&!row.dataset.search.toLowerCase().includes(needle))})});
 $('admin-order-search').oninput=e=>root.querySelectorAll('#admin-orders .workspace-row').forEach(row=>{row.hidden=!row.textContent.toLowerCase().includes(e.target.value.toLowerCase())});$('admin-user-search').oninput=e=>root.querySelectorAll('#admin-users .workspace-row').forEach(row=>{row.hidden=!row.textContent.toLowerCase().includes(e.target.value.toLowerCase())});
 $('upload-cleanup-preview').onclick=async()=>{try{const result=await apiRequest('/admin/uploads/cleanup?dry_run=true');$('maintenance-output').classList.remove('app-hidden');$('maintenance-output').textContent=JSON.stringify(result,null,2);if(result.candidate_count)openConfirm('Process upload cleanup candidates?','This permanently processes orphaned local upload files. Continue only after reviewing the preview.',async()=>{try{const done=await apiRequest('/admin/uploads/cleanup?dry_run=false',{method:'POST'});$('maintenance-output').textContent=JSON.stringify(done,null,2);toast('Upload cleanup completed');}catch(err){toast(err.message||'Cleanup failed')}})}catch(err){toast(err.message||'Cleanup preview failed')}};
 $('recommendation-snapshot').onclick=async()=>{try{const result=await apiRequest('/admin/recommendations/snapshots',{method:'POST'});$('maintenance-output').classList.remove('app-hidden');$('maintenance-output').textContent=JSON.stringify(result,null,2);toast('Recommendation snapshot created')}catch(err){toast(err.message||'Snapshot failed')}};
}
async function recommendations(){
 const personalized=Boolean(s.personalization&&s.user&&s.consent);
 const card=(p,reason)=>{const alt=`${p.name} handmade by ${p.maker}`;const photo=window.FabrixImages?.html?.(p,alt,'app-card-image',{width:600,height:450})||'';const media=photo||`<span class="app-card-visual app-card-fallback" role="img" aria-label="${escape(alt)}"></span>`;return `<article class="app-product"><a class="app-card-media" href="product.html?id=${p.id}">${media}</a><div><span class="app-eyebrow">${escape(p.category)}</span><h3>${escape(p.name)}</h3><small>${escape(p.maker)}</small></div><div class="app-row"><strong>${money(p.price)}</strong><span class="app-chip">${escape(reason)}</span></div>${link('product.html?id='+p.id,'View piece')}</article>`};
 if(api()){
   try{
     const data=await apiRequest('/recommendations?limit=9');
     const shown=data.items.map(r=>({id:r.id,name:r.name,maker:r.artisan,price:r.price,category:r.category,reason:r.reason,image:r.image,cloudinary_url:r.cloudinary_url||null,cloudinary_public_id:r.cloudinary_public_id||null}));
     root.innerHTML=`<div class="app-banner">${personalized?'Personalized discoveries use permitted shopping signals from the local API and respect eligibility filters.':'General discovery from the API: no personalization signals are used.'}</div><div class="app-row app-section"><h2>${personalized?'For your collection':'Discover handmade pieces'}</h2><a class="app-btn outline" href="account.html">Privacy settings</a></div><div class="app-cols">${shown.map(p=>card(p,p.reason)).join('')}</div>${notice()}`;
     return;
    }catch(error){
      console.warn('[FABRIX recommendation] API request failed; using local fallback',{
        status:error?.status??null,
      });
      // Fall back to the browser demo below without interrupting shopping.
    }
 }
 let ids=fav();let favorites=products.filter(x=>ids.includes(x.id));let hasLocalSavedCategories=personalized&&favorites.length>0;let ranked=[...products].sort((a,b)=>{if(!personalized)return a.id-b.id;return (favorites.some(x=>x.category===b.category)?1:0)-(favorites.some(x=>x.category===a.category)?1:0)||a.id-b.id});let shown=ranked.slice(0,9);
 const fallbackBanner=hasLocalSavedCategories?'Frontend fallback: local browser picks prioritizing categories from products you saved locally because backend recommendations were unavailable. This is not a backend-powered personalized recommendation.':'Frontend fallback: general catalog discovery because backend recommendations were unavailable. This is not a backend-powered personalized recommendation.';
 root.innerHTML=`<div class="app-banner">${fallbackBanner} <strong>This is not an ML model.</strong></div><div class="app-row app-section"><h2>${hasLocalSavedCategories?'For your collection':'Discover handmade pieces'}</h2><a class="app-btn outline" href="account.html">Privacy settings</a></div><div class="app-cols">${shown.map(p=>card(p,hasLocalSavedCategories&&favorites.some(f=>f.category===p.category)?'Similar to a saved category':'General pick')).join('')}</div>${notice()}`
}
function help(){root.innerHTML=`<div class="app-grid"><div class="app-stack"><section class="app-panel"><h2>How does FABRIX work?</h2><p class="app-muted">FABRIX is a marketplace for physical handmade products from independent artisan studios. Customers discover work, save favorites, check out through one unified cart, and track each seller’s fulfillment independently.</p></section><section class="app-panel"><h2>Payments & shipping</h2><p class="app-muted">The local API computes per-seller shipping, verifies stock atomically, records sandbox payments and uses 15-minute inventory reservations. No external payment provider is contacted.</p></section><section class="app-panel"><h2>Reviews & recommendations</h2><p class="app-muted">Verified reviews are limited to eligible delivered order items. The local FastAPI service serves consent-aware recommendations with eligibility and dismissal filtering.</p></section></div><aside class="app-panel"><h2>Quick links</h2><div class="app-stack">${link('products.html','Shop products')}${link('account.html','My account',true)}${link('orders.html','Order history',true)}${link('seller.html','Artisan workspace',true)}${link('admin.html','Admin preview',true)}</div><p class="app-footnote">Coupons, custom commissions and full returns-management workflows are outside V1.</p></aside></div>`}
function render(){({checkout,confirmation,auth,account,orders,order,seller,admin,recommendations,help}[page]||help)();initHeader()}
async function boot(){if(window.FabrixAPI?.ready)await window.FabrixAPI.ready;syncFromAPI();render()}
boot();
window.addEventListener('fabrix:catalog',()=>render());
window.addEventListener('fabrix:hydrated',()=>{syncFromAPI();render()});
})();
