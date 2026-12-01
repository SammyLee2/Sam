export const esc=value=>String(value??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
export const fmt=(v,digits=0)=>v===null||v===undefined?'—':new Intl.NumberFormat('en-NZ',{maximumFractionDigits:digits,minimumFractionDigits:digits}).format(v);
export const xfmt=v=>v==null?'—':fmt(v,2)+'×';
export const qname=q=>q?.split('-').reverse().join(' ')??'';
export const titleCase=s=>s[0].toUpperCase()+s.slice(1);
const paths={
  grid:'<rect x="3" y="3" width="7" height="7" rx="1.5"/><rect x="14" y="3" width="7" height="7" rx="1.5"/><rect x="3" y="14" width="7" height="7" rx="1.5"/><rect x="14" y="14" width="7" height="7" rx="1.5"/>',
  layers:'<path d="m3 7 9-5 9 5-9 5zM3 12l9 5 9-5M3 17l9 5 9-5"/>',
  list:'<rect x="4" y="3" width="16" height="18" rx="2"/><path d="M8 8h8M8 12h8M8 16h5"/>',
  flag:'<path d="M5 21V4c5-4 8 4 15 0v10c-7 4-10-4-15 0"/>',
  shield:'<path d="m12 2 8 3v6c0 5-3 8-8 11-5-3-8-6-8-11V5z"/><path d="m8.8 11.6 2.3 2.2 4.6-4.9"/>',
  truck:'<path d="M2 6h12v11H2zM14 10h4l4 4v3h-8"/><circle cx="6" cy="18" r="2"/><circle cx="18" cy="18" r="2"/>',
  building:'<path d="M3 21h18M5 21V5l9-3v19m0-12h5v12M8 7v1m3-2v1M8 11v1m3-2v1M8 15v1m3-2v1"/>',
  clock:'<circle cx="12" cy="12" r="9"/><path d="M12 6v6l4 2"/>',
  alert:'<path d="m10.2 4.1-8 13.8A2 2 0 0 0 4 21h16a2 2 0 0 0 1.8-3.1l-8-13.8a2.1 2.1 0 0 0-3.6 0Z"/><path d="M12 9v4m0 3v.3"/>',
  check:'<circle cx="12" cy="12" r="9"/><path d="m7.5 12 3.1 3.1 6-6.4"/>',
  database:'<ellipse cx="12" cy="5" rx="8" ry="3"/><path d="M4 5v14c0 4 16 4 16 0V5M4 12c0 4 16 4 16 0"/>',
  calendar:'<rect x="3" y="5" width="18" height="16" rx="2"/><path d="M7 3v4m10-4v4M3 11h18"/>',
  pulse:'<path d="M2 12h5l3-8 4 16 3-8h5"/>', chevron:'<path d="m9 5 7 7-7 7"/>',
  down:'<path d="m6 9 6 6 6-6"/>', menu:'<path d="M3 6h18M3 12h18M3 18h18"/>',
  book:'<path d="M3 4c4-1 6-1 9 1 3-2 5-2 9-1v15c-4-1-6-1-9 1-3-2-5-2-9-1zM12 5v15"/>',
  trend:'<path d="m3 16 6-6 4 4 8-9m-6 0h6v6"/>', flask:'<path d="M8 3h8m-6 0v6L4 19a1.5 1.5 0 0 0 1.5 2h13A1.5 1.5 0 0 0 20 19l-6-10V3M7 15h10"/>',
  search:'<circle cx="10.5" cy="10.5" r="6.8"/><path d="m16 16 5 5"/>', folder:'<path d="M3 6a2 2 0 0 1 2-2h4l2 3h8a2 2 0 0 1 2 2v10H3Z"/>',
  download:'<path d="M12 3v12m-5-5 5 5 5-5M4 16v5h16v-5"/>',
  sliders:'<path d="M3 6h7m5 0h6M3 12h2m5 0h11M3 18h11m5 0h2"/><circle cx="12.5" cy="6" r="2.5"/><circle cx="7.5" cy="12" r="2.5"/><circle cx="16.5" cy="18" r="2.5"/>'
};
export function icon(name,size=18){return '<svg class="icon" width="'+size+'" height="'+size+'" viewBox="0 0 24 24" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="1.65" stroke-linecap="round" stroke-linejoin="round">'+(paths[name]??paths.layers)+'</svg>'}
