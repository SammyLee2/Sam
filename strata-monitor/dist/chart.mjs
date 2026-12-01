import {esc,fmt} from './ui.mjs';
const NS='http://www.w3.org/2000/svg';
const at=(name,attrs,content='')=>'<'+name+' '+Object.entries(attrs).map(([k,v])=>k+'="'+esc(v)+'"').join(' ')+'>'+content+'</'+name+'>';
const txt=(x,y,value,attrs={})=>at('text',{x,y,...attrs},esc(value));
export function legend(items){return '<div class="legend">'+items.map(s=>'<span><i class="'+(s.fill?'area-key':s.dash?'dash-key':'line-key')+'" style="--ink:'+s.color+'"></i>'+esc(s.name)+'</span>').join('')+'</div>';}
export function renderChart(host,opts){
  const {labels,series,band,yLabel,xLabel}=opts, width=Math.max(255,Math.floor(host.clientWidth)), h=opts.height??205;
  const dense=width<430, left=opts.money?57:46, right=16, top=14, bottom=h-47;
  const xp=i=>left+(width-left-right)*(labels.length===1?.5:i/(labels.length-1));
  const data=series.flatMap(s=>s.values.filter(Number.isFinite)), number=v=>opts.ratio?fmt(v,2)+'×':opts.money?(v>=1000?fmt(v/1000,v%1000===0?0:1)+'k':fmt(v)):fmt(v,1);
  const min=opts.ratio?Math.min(.90,...data,...(band??[])):0, max=opts.ratio?Math.max(1.15,...data,...(band??[])):Math.max(1,...data)*1.08;
  const raw=(max-min)/4, scale=Math.pow(10,Math.floor(Math.log10(raw))), step=[1,2,2.5,5,10].map(n=>n*scale).find(n=>n>=raw-1e-10);
  const low=Math.floor((min+1e-9)/step)*step, high=Math.ceil((max-1e-9)/step)*step;
  const yp=v=>bottom-(v-low)/(high-low)*(bottom-top), parts=[];
  if(band) parts.push(at('rect',{x:left,y:yp(band[1]),width:width-left-right,height:yp(band[0])-yp(band[1]),fill:'#e8f3ed'}));
  for(let v=low;v<=high+step/100;v+=step){
    parts.push(at('line',{x1:left,x2:width-right,y1:yp(v),y2:yp(v),stroke:Math.abs(v-1)<1e-8 && opts.ratio?'#83958d':'#dce4df','stroke-dasharray':'3 4'}));
    parts.push(txt(left-8,yp(v)+4,number(v),{'text-anchor':'end'}));
  }
  labels.forEach((l,i)=>{if(!dense || i%2===0 || (labels.length<8 && i===labels.length-1))parts.push(txt(xp(i),bottom+20,l,{'text-anchor':'middle'}));});
  parts.push(txt((left+width-right)/2,h-3,xLabel,{'text-anchor':'middle',class:'axis-title'}));
  series.forEach(s=>{
    let path='',continuous=false;
    s.values.forEach((v,i)=>{if(v===null){continuous=false;return;}path+=(continuous?'L':'M')+xp(i)+','+yp(v)+' ';continuous=true;});
    parts.push(at('path',{d:path,stroke:s.color,'stroke-width':s.dash?2:2.7,'stroke-linejoin':'round',fill:'none','stroke-dasharray':s.dash?'5 5':'none'}));
    s.values.forEach((v,i)=>{
      if(v===null) return;
      if(!s.dash) parts.push(at('circle',{cx:xp(i),cy:yp(v),r:3.5,fill:'#fff',stroke:s.color,'stroke-width':2}));
      else if(s.values[i-1]==null && s.values[i+1]==null) {
        parts.push(at('line',{x1:xp(i)-8,x2:xp(i)+8,y1:yp(v),y2:yp(v),stroke:s.color,'stroke-width':2,'stroke-dasharray':'4 2'}));
      }
    });
  });
  const details=i=>(opts.pointLabels?.[i]??labels[i])+' · '+series.map(s=>s.name+' '+(s.values[i]===null?'—':number(s.values[i]))).join(' · ');
  labels.forEach((l,i)=>{const start=i===0?left-7:(xp(i-1)+xp(i))/2,end=i===labels.length-1?width-right+7:(xp(i)+xp(i+1))/2;
    parts.push(at('rect',{x:start,y:top,width:end-start,height:bottom-top,fill:'transparent',tabindex:0,'data-point':i,'aria-label':details(i)},at('title',{},esc(details(i)))));});
  host.innerHTML='<div class="y-title">'+esc(yLabel)+'</div><svg xmlns="'+NS+'" width="100%" height="'+h+'" role="group" aria-label="'+esc(yLabel+' by '+xLabel)+'">'+parts.join('')+'</svg><div class="chart-tip" hidden></div>';
  const tip=host.querySelector('.chart-tip');
  const show=e=>{const i=Number(e.currentTarget.dataset.point);tip.textContent=details(i);tip.hidden=false;tip.style.left=Math.max(0,Math.min(width-tip.offsetWidth,xp(i)-tip.offsetWidth/2))+'px';};
  host.querySelectorAll('[data-point]').forEach(el=>{el.onpointerenter=el.onfocus=show;el.onpointerleave=el.onblur=()=>{tip.hidden=true;};});
}
