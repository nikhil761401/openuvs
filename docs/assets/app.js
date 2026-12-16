(function(){
'use strict';
var $=function(s,r){return (r||document).querySelector(s)},$$=function(s,r){return [].slice.call((r||document).querySelectorAll(s))};

/* navbar: scroll state, mobile sheet, product menu */
var nav=$('header.nav'),burger=$('.burger'),links=$('#links');
function onScroll(){if(nav)nav.classList.toggle('scrolled',window.scrollY>8)}
onScroll();window.addEventListener('scroll',onScroll,{passive:true});
function setSheet(o){if(!burger)return;links.classList.toggle('show',o);burger.setAttribute('aria-expanded',o);burger.setAttribute('aria-label',o?'Close menu':'Open menu');document.body.style.overflow=o?'hidden':''}
if(burger){burger.addEventListener('click',function(){setSheet(!links.classList.contains('show'))})}
var dds=$$('.has');
function closeDD(except){dds.forEach(function(li){if(li!==except){li.classList.remove('open');$('.dd',li).setAttribute('aria-expanded','false')}})}
dds.forEach(function(li){var b=$('.dd',li);
 b.addEventListener('click',function(e){e.stopPropagation();var o=!li.classList.contains('open');closeDD(li);li.classList.toggle('open',o);b.setAttribute('aria-expanded',o)});
 li.addEventListener('keydown',function(e){if(e.key==='Escape'){li.classList.remove('open');b.setAttribute('aria-expanded','false');b.focus()}});
 li.addEventListener('focusout',function(e){if(!li.contains(e.relatedTarget)){li.classList.remove('open');b.setAttribute('aria-expanded','false')}})});
document.addEventListener('click',function(e){if(!e.target.closest('.has'))closeDD(null)});
document.addEventListener('keydown',function(e){if(e.key==='Escape'&&links&&links.classList.contains('show')){setSheet(false);burger.focus()}});
window.addEventListener('resize',function(){if(window.innerWidth>860)setSheet(false)});
$$('#links a').forEach(function(a){a.addEventListener('click',function(){setSheet(false)})});

/* copy buttons */
$$('.copy').forEach(function(c){c.addEventListener('click',function(){var t=(c.parentNode.querySelector('pre:not([hidden])')||c.parentNode.querySelector('pre')).innerText;
 function done(){c.textContent='Copied';setTimeout(function(){c.textContent='Copy'},1600)}
 if(navigator.clipboard&&navigator.clipboard.writeText){navigator.clipboard.writeText(t).then(done,function(){})}
 else{var ta=document.createElement('textarea');ta.value=t;document.body.appendChild(ta);ta.select();try{document.execCommand('copy');done()}catch(e){}document.body.removeChild(ta)}})});

/* tabs (result / json / steps) */
$$('[data-tabs]').forEach(function(box){var tabs=$$('[role=tab]',box),panels=$$('[role=tabpanel]',box);
 function pick(t,focus){tabs.forEach(function(x){var on=x===t;x.setAttribute('aria-selected',on);x.tabIndex=on?0:-1});
  panels.forEach(function(p){p.hidden=p.id!==t.getAttribute('aria-controls')});if(focus)t.focus()}
 tabs.forEach(function(t,i){t.addEventListener('click',function(){pick(t)});
  t.addEventListener('keydown',function(e){var k=e.key,n=null;
   if(k==='ArrowRight'||k==='ArrowDown')n=tabs[(i+1)%tabs.length];else if(k==='ArrowLeft'||k==='ArrowUp')n=tabs[(i-1+tabs.length)%tabs.length];else if(k==='Home')n=tabs[0];else if(k==='End')n=tabs[tabs.length-1];
   if(n){e.preventDefault();pick(n,true)}})})});

/* metrics explorer with validation */
var m=$('#metrics');
if(m){var S=$('#iS',m),F=$('#iF',m),H=$('#iH',m),o=$('#mout',m),rd=$('#mread',m);
 var fmt=function(x){return (Math.round(x*100)/100).toFixed(2)};
 var parse=function(inp){var v=inp.value.trim();
  if(inp.validity&&inp.validity.badInput)return{err:'Enter a number, for example 0.47.'};
  if(v==='')return{err:'Required. Enter a number from 0 to 1.'};
  var n=Number(v);if(!isFinite(n))return{err:'Enter a number, for example 0.47.'};
  if(n<0)return{err:'Must not be negative. Use a value from 0 to 1.'};
  if(n>1)return{err:'Must not be greater than 1. Use a value from 0 to 1.'};
  return{n:n}};
 var setErr=function(inp,msg){var e=$('#e'+inp.id.slice(1),m);if(msg){e.textContent=msg;e.hidden=false;inp.setAttribute('aria-invalid','true')}else{e.textContent='';e.hidden=true;inp.removeAttribute('aria-invalid')}};
 var run=function(){var ps=[S,F,H].map(parse),bad=false;
  [S,F,H].forEach(function(inp,i){setErr(inp,ps[i].err||'');if(ps[i].err)bad=true});
  if(bad){o.innerHTML='<div class="invalid">No result is shown while S, F or H is invalid. Each must be a number from 0 to 1.</div>';rd.textContent='';return}
  var s=ps[0].n,f=ps[1].n,h=ps[2].n;
  var por=(f===0)?'<b>null</b><span>PoR_error: the denominator F is exactly zero</span>':'<b>'+fmt(s/f*100)+'</b><span>PoR = S / F x 100</span>';
  var poh=(h===0)?'<b>null</b><span>PoH_error: the denominator H is exactly zero</span>':'<b>'+fmt(s/h*100)+'</b><span>PoH = S / H x 100</span>';
  o.innerHTML='<div>'+por+'</div><div>'+poh+'</div>';
  var r=[];if(f>0)r.push(s/f*100>100?'PoR above 100: better than the random baseline.':'PoR at or below 100: not better than the random baseline.');
  if(h>0)r.push(s/h*100<100?'PoH below 100: below the human reference bound.':'PoH at or above 100: at or above the human reference bound.');
  rd.textContent=r.join(' ')};
 [S,F,H].forEach(function(e){e.addEventListener('input',run)});
 $$('[data-preset]',m).forEach(function(p){p.addEventListener('click',function(){var v=p.getAttribute('data-preset').split(',');S.value=v[0];F.value=v[1];H.value=v[2];run()})});run()}

/* protocol explorer */
var pe=$('#protocol');
if(pe){var ds=$('#pds',pe),ov=$('#pov',pe),res=$('#pres',pe);
 var pr=function(){var d=ds.value,x=ov.value,def=d==='SumMe'?'max':(d==='TVSum'?'avg':null),used=x!=='none'?x:def;
  var t='<dl class="kv"><dt>Dataset</dt><dd>'+d+'</dd><dt>Default convention</dt><dd>'+(def||'none, so a hard error without --eval-metric')+'</dd><dt>--eval-metric</dt><dd>'+(x==='none'?'not given':x+' (explicit override)')+'</dd><dt>Recorded in the result</dt><dd><b>'+(used||'error: no convention can be chosen')+'</b></dd><dt>Trials and proportion</dt><dd>100 and 0.15 by default (--n-trials and --proportion override them)</dd><dt>Random-baseline seed</dt><dd>mandatory: --algorithm1-seed INT or --seed-registry PATH</dd></dl>';
  if(def&&x!=='none'&&x!==def)t+='<div class="note" style="margin-bottom:0"><p>This overrides the dataset default. The deviation is written to the result JSON, so it stays visible.</p></div>';
  res.innerHTML=t};
 ds.addEventListener('change',pr);ov.addEventListener('change',pr);pr()}

/* scroll reveal */
var rv=$$('.rv');
if('IntersectionObserver' in window&&!window.matchMedia('(prefers-reduced-motion: reduce)').matches){
 var io=new IntersectionObserver(function(es){es.forEach(function(e){if(e.isIntersecting){e.target.classList.add('in');io.unobserve(e.target)}})},{threshold:.12,rootMargin:'0px 0px -6% 0px'});
 rv.forEach(function(el){io.observe(el)})}
else{rv.forEach(function(el){el.classList.add('in')});document.documentElement.classList.add('no-rv')}

/* js flag */
document.documentElement.className+=' js';

/* journey cards: click a card to read a few points under the row */
$$('[data-jny]').forEach(function(box){var btns=$$('.jb',box),panels=$$('.jp',box);
 function pick(i){btns.forEach(function(b,k){var on=k===i;b.setAttribute('aria-expanded',on?'true':'false');b.parentNode.classList.toggle('you',on)});
  panels.forEach(function(p,k){if(k===i){p.removeAttribute('hidden')}else{p.setAttribute('hidden','')}})}
 btns.forEach(function(b,i){b.addEventListener('click',function(){pick(i)})});pick(0)});

/* operating system tabs on commands; one choice applies to every command on the page */
(function(){var KEY='openuvs-os';var groups=$$('[data-os-group]');if(!groups.length)return;
 function guess(){var p=((navigator.userAgentData&&navigator.userAgentData.platform)||navigator.platform||navigator.userAgent||'').toLowerCase();
  if(p.indexOf('win')>-1)return'windows';if(p.indexOf('mac')>-1||p.indexOf('iphone')>-1||p.indexOf('ipad')>-1)return'macos';return'linux'}
 var cur;try{cur=localStorage.getItem(KEY)}catch(e){}
 if(cur!=='windows'&&cur!=='macos'&&cur!=='linux')cur=guess();
 function apply(os){groups.forEach(function(g){$$('.ostabs button',g).forEach(function(b){var on=b.getAttribute('data-os')===os;b.setAttribute('aria-selected',on?'true':'false');b.tabIndex=on?0:-1});
   $$('pre',g).forEach(function(pr){if(pr.getAttribute('data-os')===os){pr.removeAttribute('hidden')}else{pr.setAttribute('hidden','')}})})}
 groups.forEach(function(g){var tabs=$$('.ostabs button',g);tabs.forEach(function(b,i){
   b.addEventListener('click',function(){cur=b.getAttribute('data-os');try{localStorage.setItem(KEY,cur)}catch(e){}apply(cur)});
   b.addEventListener('keydown',function(e){var n=e.key==='ArrowRight'?i+1:e.key==='ArrowLeft'?i-1:null;if(n===null)return;n=(n+tabs.length)%tabs.length;tabs[n].focus();tabs[n].click();e.preventDefault()})})});
 apply(cur)})();
})();
