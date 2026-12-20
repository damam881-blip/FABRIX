'use strict';
// Frontend-only demo data. Replace this array with API responses during backend integration.

const byId = id => document.getElementById(id);
const safeLoad = (key, fallback) => {try {const value=JSON.parse(localStorage.getItem(key));return value === null ? fallback : value;} catch {return fallback;}};
const escapeHtml = value => String(value ?? '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
let favorites = safeLoad('fabrix-favorites',[]).filter(id=>products.some(p=>p.id===id));
let cart = safeLoad('fabrix-cart',{});
let personalization = safeLoad('fabrix-personalization',false);
let searchTerm = '';
let activeCategory = '';
let maxPrice = Infinity;
let currentDrawer = 'cart';
let toastTimeout;
const persist = () => {localStorage.setItem('fabrix-favorites',JSON.stringify(favorites));localStorage.setItem('fabrix-cart',JSON.stringify(cart));localStorage.setItem('fabrix-personalization',JSON.stringify(personalization));};
const countCart = () => Object.values(cart).reduce((sum,n)=>sum+Number(n||0),0);
function updateCounters(){byId('cart-count').textContent=countCart();byId('favorite-count').textContent=favorites.length;byId('favorite-count').classList.toggle('hidden',!favorites.length);}
function toast(message){const node=byId('toast');node.textContent=message;node.classList.add('show');clearTimeout(toastTimeout);toastTimeout=setTimeout(()=>node.classList.remove('show'),2500);}
function productCard(product,reason){const isSaved=favorites.includes(product.id);const reasonHtml=reason?`<div class="product-reason">${escapeHtml(reason)}</div>`:'';return `<article class="product-card"><a class="product-visual bg-${product.bg}" href="product.html?id=${product.id}" aria-label="View ${product.name}"><span class="product-tag">${product.tag}</span>${window.FabrixImages?.html?.(product, `${product.name} handmade by ${product.maker}`, "product-photo", {width:600,height:750}) || ""}<span class="product-blob"></span><span class="sparkle" aria-hidden="true">✧</span></a><div class="product-info"><div class="product-title-row"><a class="product-title" href="product.html?id=${product.id}">${product.name}</a><button class="heart ${isSaved?'is-saved':''}" data-favorite="${product.id}" aria-label="${isSaved?'Remove':'Save'} ${product.name}" aria-pressed="${isSaved}"><span aria-hidden="true">${isSaved?'♥':'♡'}</span></button></div><p class="artisan-name">${escapeHtml(product.maker)}</p>${reasonHtml}<div class="product-meta"><strong>$${product.price}</strong><span class="rating">★ 4.9 <small>demo</small></span></div></div></article>`;}
function filtered(productsList){return productsList.filter(p=>(!activeCategory||p.category===activeCategory)&&p.price<=maxPrice&&(!searchTerm||`${p.name} ${p.maker} ${p.category}`.toLowerCase().includes(searchTerm)));}

// Homepage "Recommended for you" section reuses the backend recommendation
// endpoint, the same source as the dedicated Recommendations page.
const RECOMMENDED_COUNT = 4;
let recommendedState = 'pending';
let recommendedItems = [];
let recommendedRequestStarted = false;
function catalogProductById(id){return (Array.isArray(window.products)?window.products:products).find(p=>p.id===Number(id))||null;}
function recommendationProduct(item){
  const base = catalogProductById(item.id) || {};
  return {id:item.id,name:item.name||base.name,maker:item.artisan||base.maker||'FABRIX Maker',price:item.price??base.price,category:item.category||base.category,tag:base.tag||'',bg:base.bg||1,rating:base.rating,status:base.status,image:item.image||base.image||'',cloudinary_url:item.cloudinary_url||base.cloudinary_url||null,cloudinary_public_id:item.cloudinary_public_id||base.cloudinary_public_id||null,reason:item.reason||''};
}
function renderRecommendedSection(){
  const grid = byId('recommended-grid');
  if(!grid)return;
  if(recommendedState === 'pending'){
    grid.innerHTML = '<p class="recommended-loading">Loading recommendations...</p>';
    return;
  }
  if(recommendedState !== 'ready' || !recommendedItems.length){
    grid.innerHTML = '<p class="recommended-empty">No recommendations available.</p>';
    return;
  }
  grid.innerHTML = recommendedItems.slice(0, RECOMMENDED_COUNT).map(p=>productCard(p, p.reason)).join('');
}
async function loadHomepageRecommendations(){
  if(recommendedRequestStarted)return;
  recommendedRequestStarted = true;
  try{
    if(window.FabrixAPI?.ready)await window.FabrixAPI.ready;
  }catch(error){}
  const client = window.FabrixAPI;
  if(!client || !client.enabled){
    recommendedState = 'ready';
    recommendedItems = filtered(products).slice(0, RECOMMENDED_COUNT);
    renderRecommendedSection();
    return;
  }
  try{
    const data = await client.request('/recommendations?limit=' + RECOMMENDED_COUNT);
    const items = (data && data.items) ? data.items : [];
    recommendedItems = items.map(recommendationProduct).slice(0, RECOMMENDED_COUNT);
    recommendedState = 'ready';
  }catch(error){
    console.warn('[FABRIX recommendation] homepage request failed',{status:error?.status??null});
    recommendedState = 'error';
  }
  renderRecommendedSection();
}
function renderProducts(){const trend=filtered(products);byId('trending-grid').innerHTML=trend.map(productCard).join('');renderRecommendedSection();byId('no-results').classList.toggle('hidden',trend.length!==0);updateCounters();}
function toggleFavorite(id){favorites=favorites.includes(id)?favorites.filter(x=>x!==id):[...favorites,id];persist();renderProducts();if(byId('drawer').classList.contains('open'))renderDrawer();toast(favorites.includes(id)?'Added to saved pieces':'Removed from saved pieces');}
function addToCart(id){const product=products.find(p=>p.id===id);if(!product)return;if((cart[id]||0)>=product.stock){toast('No more stock available in this demo');return;}cart[id]=(cart[id]||0)+1;persist();updateCounters();toast(`${product.name} added to your cart`);}
function openDrawer(type){currentDrawer=type;byId('drawer-title').textContent=type==='favorites'?'Saved pieces':'Your cart';renderDrawer();byId('overlay').classList.remove('hidden');byId('drawer').classList.add('open');byId('drawer').setAttribute('aria-hidden','false');byId('drawer').removeAttribute('inert');byId('drawer-close').focus();}
function closeDrawer(){byId('overlay').classList.add('hidden');byId('drawer').classList.remove('open');byId('drawer').setAttribute('aria-hidden','true');byId('drawer')?.setAttribute('inert','');}
function renderDrawer(){const content=byId('drawer-content');if(currentDrawer==='favorites'){const saved=products.filter(p=>favorites.includes(p.id));content.innerHTML=saved.length?saved.map(p=>`<div class="drawer-item"><div class="drawer-thumb" data-product-id="${p.id}">${window.FabrixImages?.html?.(p, p.name, "drawer-photo", {width:120,height:120}) || ""}</div><div><h3>${p.name}</h3><small>${p.maker} · $${p.price}</small><div class="drawer-controls"><button data-add="${p.id}">Add to cart</button><button data-favorite="${p.id}">Remove</button></div></div></div>`).join(''):'<p class="drawer-empty">You haven’t saved anything yet.<br>Explore our curated pieces and tap ♡.</p>';return;}const entries=Object.entries(cart).filter(([id,quantity])=>quantity>0&&products.some(p=>p.id===Number(id)));if(!entries.length){content.innerHTML='<p class="drawer-empty">Your bag is waiting for something special.<br>Explore handmade finds to get started.</p>';return;}const total=entries.reduce((sum,[id,n])=>sum+products.find(p=>p.id===Number(id)).price*n,0);content.innerHTML=entries.map(([id,n])=>{const p=products.find(p=>p.id===Number(id));return `<div class="drawer-item"><div class="drawer-thumb" data-product-id="${p.id}">${window.FabrixImages?.html?.(p, p.name, "drawer-photo", {width:120,height:120}) || ""}</div><div><h3>${p.name}</h3><small>${p.maker} · $${p.price}</small><div class="drawer-controls"><button aria-label="Remove one ${p.name}" data-qty="${id}" data-delta="-1">−</button><span>${n}</span><button aria-label="Add one ${p.name}" data-qty="${id}" data-delta="1">+</button></div></div><button class="drawer-remove" data-remove="${id}" aria-label="Remove ${p.name}">×</button></div>`;}).join('')+`<div class="drawer-total"><span>Subtotal</span><strong>$${total.toFixed(2)}</strong></div><p style="font-size:11px;color:#777">Shipping and tax are not calculated in this frontend demo.</p><button class="drawer-checkout" id="checkout-demo">Checkout (demo only)</button>`;}
function changeQuantity(id,delta){const p=products.find(p=>p.id===id);if(!p)return;const next=(cart[id]||0)+delta;if(next>p.stock){toast('Stock limit reached');return;}if(next<=0)delete cart[id];else cart[id]=next;persist();updateCounters();renderDrawer();}
function openProduct(id){const p=products.find(p=>p.id===id);if(!p)return;byId('modal-body').innerHTML=`<div class="modal-layout"><div class="modal-visual" data-product-id="${p.id}">${window.FabrixImages?.html?.(p, `${p.name} handmade by ${p.maker}`, "modal-photo", {width:600,height:450}) || ""}</div><div><div class="eyebrow">${p.category}</div><h2 id="modal-title">${p.name}</h2><p>Thoughtfully created by ${p.maker}. A unique handmade piece from the FABRIX collection.</p><p><strong>$${p.price}</strong> · ★ 4.9</p><p>${p.stock} available in this demo</p><button class="btn btn-dark" data-add="${p.id}">Add to cart →</button></div></div>`;byId('product-modal').classList.remove('hidden');byId('modal-close').focus();}
function closeProduct(){byId('product-modal').classList.add('hidden');}
function applyFilter(category='',price=Infinity){activeCategory=category;maxPrice=price;searchTerm='';byId('search-input').value='';renderProducts();toast(category?`Showing ${category}`:Number.isFinite(price)?'Showing gifts under $50':'Showing all pieces');}
byId('year').textContent=new Date().getFullYear();renderProducts();
window.addEventListener('fabrix:catalog',()=>renderProducts());
byId('personalization-toggle').setAttribute('aria-pressed',String(personalization));byId('personalization-label').textContent=personalization?'Personalization on':'Personalization off';
byId('search-form').addEventListener('submit',e=>{e.preventDefault();searchTerm=byId('search-input').value.trim().toLowerCase();activeCategory='';maxPrice=Infinity;renderProducts();byId('trending').scrollIntoView({behavior:'smooth'});});
byId('search-input').addEventListener('input',e=>{searchTerm=e.target.value.trim().toLowerCase();activeCategory='';maxPrice=Infinity;renderProducts();});
function renderPersonalization(){byId('personalization-toggle').setAttribute('aria-pressed',String(personalization));byId('personalization-label').textContent=personalization?'Personalization on':'Personalization off';}
function syncFavoritesFromAPI(){
  const state = window.FabrixAPI?.hydrated;
  if(state && Array.isArray(state.favorites)){
    favorites = state.favorites.filter(id=>products.some(p=>p.id===Number(id)));
    persist();
  }
}
function syncPersonalizationFromAPI(){const user=window.FabrixAPI?.hydrated?.user;if(!user)return;personalization=Boolean(user.consent&&user.personalization);renderPersonalization();}
window.FabrixAPI?.ready?.then(()=>{syncPersonalizationFromAPI();syncFavoritesFromAPI();});
window.addEventListener('fabrix:hydrated',()=>{syncFavoritesFromAPI();renderRecommendedSection();});
loadHomepageRecommendations();
byId('personalization-toggle').addEventListener('click',async()=>{const previous=personalization;const next=!previous;personalization=next;renderPersonalization();if(window.FabrixAPI?.enabled&&window.FabrixAPI.token()){try{await window.FabrixAPI.request('/users/me',{method:'PATCH',body:{personalization:next}});await window.FabrixAPI.hydrate();syncPersonalizationFromAPI();toast('Preference saved');}catch(error){personalization=previous;renderPersonalization();console.warn('[FABRIX recommendation tracking] personalization update failed',{status:error?.status??null});toast('Preference could not be saved');}return;}persist();toast(next?'Personalization enabled locally':'Personalization disabled locally');});
byId('newsletter-form').addEventListener('submit',e=>{e.preventDefault();const email=byId('newsletter-email');if(!email.reportValidity())return;byId('newsletter-message').textContent='Thanks for joining! This is a demo — no email was sent.';email.value='';});
byId('favorites-nav').addEventListener('click',()=>openDrawer('favorites'));
byId('cart-nav').addEventListener('click',()=>openDrawer('cart'));
byId('account-nav').addEventListener('click',()=>toast('Account sign-in will be available with backend integration'));
byId('drawer-close').addEventListener('click',closeDrawer);byId('overlay').addEventListener('click',closeDrawer);
byId('modal-close').addEventListener('click',closeProduct);byId('product-modal').addEventListener('click',e=>{if(e.target===byId('product-modal'))closeProduct();});
byId('menu-toggle').addEventListener('click',()=>{const nav=byId('category-nav');nav.classList.toggle('open');byId('menu-toggle').setAttribute('aria-expanded',String(nav.classList.contains('open')));});
document.addEventListener('click',e=>{const favorite=e.target.closest('[data-favorite]');const add=e.target.closest('[data-add]');const open=e.target.closest('[data-open]');const qty=e.target.closest('[data-qty]');const remove=e.target.closest('[data-remove]');const filter=e.target.closest('[data-filter], [data-category]');const under50=e.target.closest('[data-under50]');if(favorite)toggleFavorite(Number(favorite.dataset.favorite));else if(add){addToCart(Number(add.dataset.add));if(byId('drawer').classList.contains('open'))renderDrawer();}else if(open)openProduct(Number(open.dataset.open));else if(qty)changeQuantity(Number(qty.dataset.qty),Number(qty.dataset.delta));else if(remove){delete cart[remove.dataset.remove];persist();updateCounters();renderDrawer();}else if(filter && filter.getAttribute('href')?.startsWith('#'))applyFilter(filter.dataset.filter||filter.dataset.category);else if(under50 && under50.getAttribute('href')?.startsWith('#'))applyFilter('',50);else if(e.target.id==='checkout-demo')toast('Checkout is not connected — frontend demo only');else if(e.target.id==='view-all')applyFilter();});
document.addEventListener('keydown',e=>{if(e.key==='Escape'){closeDrawer();closeProduct();}if((e.ctrlKey||e.metaKey)&&e.key.toLowerCase()==='k'){e.preventDefault();byId('search-input').focus();}});
