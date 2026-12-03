/* Visual effects: neural-network hero canvas, typed headline, rail scroll-spy. */
(function(){
const reduce=matchMedia('(prefers-reduced-motion: reduce)').matches;
const c=document.getElementById('net');
if(c&&!reduce){const x=c.getContext('2d');let w,h,P=[],m={x:-999,y:-999};
const fit=()=>{w=c.width=c.offsetWidth;h=c.height=c.offsetHeight;P=Array.from({length:Math.min(70,w/16|0)},()=>({x:Math.random()*w,y:Math.random()*h,vx:(Math.random()-.5)*.35,vy:(Math.random()-.5)*.35}))};
fit();addEventListener('resize',fit);c.parentElement.onmousemove=e=>{const r=c.getBoundingClientRect();m.x=e.clientX-r.left;m.y=e.clientY-r.top};
(function t(){x.clearRect(0,0,w,h);const col=document.documentElement.dataset.theme==='dark'?'139,123,255':'109,74,255';
for(const p of P){p.x+=p.vx;p.y+=p.vy;if(p.x<0||p.x>w)p.vx*=-1;if(p.y<0||p.y>h)p.vy*=-1;x.fillStyle=`rgba(${col},.8)`;x.beginPath();x.arc(p.x,p.y,1.8,0,7);x.fill();}
for(let i=0;i<P.length;i++)for(let j=i+1;j<P.length;j++){const d=Math.hypot(P[i].x-P[j].x,P[i].y-P[j].y);if(d<130){x.strokeStyle=`rgba(${col},${.35*(1-d/130)})`;x.beginPath();x.moveTo(P[i].x,P[i].y);x.lineTo(P[j].x,P[j].y);x.stroke();}}
for(const p of P){const d=Math.hypot(p.x-m.x,p.y-m.y);if(d<150){x.strokeStyle=`rgba(34,211,238,${.6*(1-d/150)})`;x.beginPath();x.moveTo(p.x,p.y);x.lineTo(m.x,m.y);x.stroke();}}
requestAnimationFrame(t)})();}
const el=document.getElementById('typed');
if(el&&!reduce){const W=['Learn on real projects.','Automate real business work.','Ship LLM apps and agents.','Land internships that count.'];let i=0,k=0,del=false;
(function s(){const f=W[i];el.textContent=f.slice(0,k);if(!del&&k===f.length){del=true;return setTimeout(s,1800)}if(del&&k===0){del=false;i=(i+1)%W.length}k+=del?-1:1;setTimeout(s,del?28:55)})();}
const links=[...document.querySelectorAll('nav.main a')];
const io=new IntersectionObserver(es=>es.forEach(e=>{if(e.isIntersecting)links.forEach(a=>a.classList.toggle('on',a.getAttribute('href')==='#'+e.target.id))}),{rootMargin:'-40% 0px -55% 0px'});
links.forEach(a=>{const t=document.querySelector(a.getAttribute('href'));t&&io.observe(t)});
})();
