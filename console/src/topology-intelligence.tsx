import React,{useState} from 'react';
import {Cpu,Radio,Server,Pause,Play,ArrowUpRight,Activity} from 'lucide-react';
import type {Bundle,Resource,Finding} from './types';

export function FlowToggle({enabled,change}:{enabled:boolean;change:(v:boolean)=>void}){
 return <button className="flow-toggle" aria-pressed={enabled} aria-label={enabled?'Pause cable animation':'Play cable animation'} onClick={()=>change(!enabled)}>{enabled?<Pause size={12}/>:<Play size={12}/>}<span>{enabled?'Trace on':'Trace off'}</span></button>;
}
function locality(b:Bundle,n:Resource):number|null{
 const evidence=b.report.assessment.policy_result.evidence_report;
 const claim=evidence.results.find(c=>c.resource_id===n.id&&c.attribute==='device_numa_node'&&c.status==='CONSISTENT');
 if(!claim)return null;
 const values=evidence.provenance.filter(p=>claim.applicable_evidence_ids.includes(p.original.id)&&p.normalized_unit==='numa_node'&&p.original.evidence_type==='observed'&&p.normalized_value!==null).map(p=>Number(p.normalized_value));
 if(!values.length||!values.every(v=>Number.isSafeInteger(v)&&v>=0&&v===values[0]))return null;
 const value=values[0];
 const declared=b.edges.filter(e=>e.connection_type==='numa_affinity'&&(e.source===n.id||e.target===n.id)).map(e=>b.nodes.find(x=>x.id===(e.source===n.id?e.target:e.source))).filter(x=>x?.type==='CPU').map(x=>x!.attributes.numa_node);
 if(new Set(declared).size>1||declared.some(d=>d!=null&&d!==value))return null;
 return value;
}
export function NumaTopology({b,select,inspect,compact=false,selected=''}:{b:Bundle;select:(id:string)=>void;inspect?:(id:string)=>void;compact?:boolean;selected?:string}){
 const [flow,setFlow]=useState(true);
 const a=b.report.assessment, alloc=a.allocation;
 const gpus=new Set(alloc.gpu_ids),nics=new Set(alloc.nic_ids);
 const devices=b.nodes.filter(n=>gpus.has(n.id)||nics.has(n.id));
 const value=new Map(devices.map(n=>[n.id,locality(b,n)]));
 const owners=new Map(devices.map(n=>[n.id,String(n.attributes.node_id)]));
 const pairs=b.edges.filter(e=>e.connection_type==='pcie'&&((gpus.has(e.source)&&nics.has(e.target))||(nics.has(e.source)&&gpus.has(e.target)))).map(e=>({...e,gpu:gpus.has(e.source)?e.source:e.target,nic:nics.has(e.source)?e.source:e.target})).map(e=>({...e,tone:owners.get(e.gpu)!==owners.get(e.nic)||value.get(e.gpu)==null||value.get(e.nic)==null?'unknown':value.get(e.gpu)===value.get(e.nic)?'good':'warn'}));
 const unpaired=devices.filter(n=>!pairs.some(p=>p.gpu===n.id||p.nic===n.id));
 const finding=a.policy_findings.find(f=>f.requirement_id==='network.affinity.same_numa');
 const hostIds=[...new Set([...alloc.node_ids,...devices.map(n=>String(n.attributes.node_id))])];
 const laneCounts=new Map<string,number>();for(const n of devices){const key=[owners.get(n.id),value.get(n.id)??'unknown',n.type].join('|');laneCounts.set(key,(laneCounts.get(key)||0)+1)}
 const uniformRows=Math.max(1,...laneCounts.values());
 if(compact)return <div className="numa-compact"><div className="numa-compact-metrics">{[['good','Local',pairs.filter(p=>p.tone==='good').length],['warn','Cross',pairs.filter(p=>p.tone==='warn').length],['unknown','Unknown',pairs.filter(p=>p.tone==='unknown').length]].map(([t,l,c])=><span key={l}><i className={'status-dot '+t}/>{l}<b>{c}</b></span>)}</div><div className="numa-mini-pairs">{pairs.slice(0,6).map(p=><button key={p.connection_id||p.gpu+p.nic} className={'numa-mini-pair '+p.tone} onClick={()=>select(p.connection_id||p.gpu)} title={p.gpu+' → '+p.nic+' · '+(p.tone==='good'?'same NUMA':p.tone==='warn'?'cross NUMA':'unresolved')}><span><Cpu size={13}/><small>{p.gpu}</small><b>{value.get(p.gpu)??'?'}</b></span><i className="numa-mini-cable"/><span><Radio size={13}/><small>{p.nic}</small><b>{value.get(p.nic)??'?'}</b></span></button>)}{!pairs.length&&<p className="inline-empty">No explicit GPU–NIC pairs.</p>}</div><div className="numa-mini-foot">{pairs.length>6?pairs.length+' pairs · first 6 shown · ':''}{unpaired.length?unpaired.length+' unpaired · ':''}{finding?'Policy '+finding.status:'No locality policy'}</div></div>;
 return <div className="numa-workbench">
 <div className="numa-heading"><div><h3>Topology & accelerator intelligence</h3><p>GPU-to-NIC locality · candidate allocation</p></div><FlowToggle enabled={flow} change={setFlow}/></div>
 <div className="numa-metrics">{[['good','Same NUMA',pairs.filter(p=>p.tone==='good').length],['warn','Cross NUMA',pairs.filter(p=>p.tone==='warn').length],['unknown','Unresolved pairs',pairs.filter(p=>p.tone==='unknown').length],['unknown','Unpaired devices',unpaired.length]].map(([tone,label,count])=><div key={label}><span><i className={'status-dot '+tone}/>{label}</span><b>{count}</b></div>)}</div>
 <div className="numa-legend" aria-label="NUMA connection legend"><span className="good"><i/>Same NUMA</span><span className="warn"><i/>Cross NUMA</span><span className="unknown"><i/>Unresolved / missing evidence</span><span className="numa-legend-note">Animated trace · illustrative only</span></div>
 <div className="numa-hosts">{hostIds.map(host=>{
 const local=devices.filter(n=>owners.get(n.id)===host);
 const zones=[...new Set(local.map(n=>value.get(n.id)??null))].sort((a,b)=>(a??Infinity)-(b??Infinity));
 const w=Math.max(450,zones.length*224+28), positions=new Map<string,{x:number;y:number;zone:number}>();
 const lane= (z:number|null,type:string)=>local.filter(n=>(value.get(n.id)??null)===z&&n.type===type);
 const rows=uniformRows;
 const zw=(w-24)/Math.max(zones.length,1), top=63, gap=48, pitch=34, nicTop=top+rows*pitch+gap;
 zones.forEach((z,i)=>['GPU','NetworkAdapter'].forEach((type,t)=>lane(z,type).forEach((n,j)=>positions.set(n.id,{x:12+i*zw+zw/2,y:(t?nicTop:top)+j*pitch,zone:i}))));
 const height=nicTop+rows*pitch+8;
 const location=(n:Resource)=>positions.get(n.id)!;
 return <section className="numa-host" key={host}><button className="numa-host-title" onClick={()=>select(host)}><Server size={14}/><b>{host}</b><span>{local.length} selected devices</span><ArrowUpRight size={12}/></button><div className={'numa-scroll '+(flow?'flow-on':'flow-off')}><svg role="group" aria-label={'NUMA locality for '+host} viewBox={'0 0 '+w+' '+height} style={{minWidth:Math.min(w,490)}}>
 {zones.map((z,i)=><g key={String(z)}><rect className="numa-zone" x={12+i*zw+4} y={8} width={zw-8} height={height-17} rx="7"/><text className="numa-zone-label" x={12+i*zw+15} y={25}>{z===null?'UNRESOLVED':'NUMA '+z}</text><text className="numa-lane-label" textAnchor="middle" x={12+i*zw+zw/2} y={43}>GPU / ACCELERATOR</text><text className="numa-lane-label" textAnchor="middle" x={12+i*zw+zw/2} y={nicTop-19}>NETWORK ADAPTER</text></g>)}
 {pairs.filter(p=>positions.has(p.gpu)&&positions.has(p.nic)).map(p=>{const g=positions.get(p.gpu)!,n=positions.get(p.nic)!;const same=g.zone===n.zone, direction=n.zone>=g.zone?1:-1, bend=top+rows*pitch+5, offset=14;
 const sx=g.x+direction*72, tx=n.x-direction*72;
 const d=same ? `M${g.x+72} ${g.y} H${g.x+86} Q${g.x+94} ${g.y} ${g.x+94} ${g.y+8} V${n.y-8} Q${g.x+94} ${n.y} ${g.x+86} ${n.y} H${n.x+72}`
 : `M${sx} ${g.y} H${sx+direction*offset} V${bend} Q${sx+direction*offset} ${bend+5} ${sx+direction*(offset+5)} ${bend+5} H${tx-direction*(offset+5)} Q${tx-direction*offset} ${bend+5} ${tx-direction*offset} ${bend+10} V${n.y} H${tx}`;return <g key={p.connection_id||p.gpu+p.nic} className={'numa-edge '+p.tone+(selected===(p.connection_id||p.gpu)?' selected-numa':'')} role="button" tabIndex={0} aria-label={'Inspect '+p.gpu+' to '+p.nic+' '+p.tone} aria-pressed={selected===(p.connection_id||p.gpu)} onClick={()=>select(p.connection_id||p.gpu)} onKeyDown={e=>{if(e.key==='Enter'||e.key===' '){e.preventDefault();select(p.connection_id||p.gpu)}}}><path d={d} className="cable-hit"/><path d={d} className="numa-line"/><path d={d} className="cable-trace"/><title>{p.gpu} → {p.nic} · {p.tone==='good'?'same NUMA':p.tone==='warn'?'cross NUMA':'unresolved'}</title></g>})}
 {local.map(n=>{const p=location(n);if(!p)return null;return <g key={n.id} className={'numa-device'+(selected===n.id?' selected-numa':'')} transform={'translate('+(p.x-72)+' '+(p.y-12)+')'} role="button" tabIndex={0} aria-label={'Inspect '+n.id} aria-pressed={selected===n.id} onClick={()=>select(n.id)} onKeyDown={e=>{if(e.key==='Enter'||e.key===' '){e.preventDefault();select(n.id)}}}><rect width="144" height="24" rx="4"/>{n.type==='GPU'?<Cpu x={8} y={5} size={14}/>:<Radio x={8} y={5} size={14}/>}<text x="28" y="16">{n.id.length>18?n.id.slice(0,16)+'…':n.id}</text><title>{n.id} · {n.type} · {value.get(n.id)==null?'NUMA unresolved':'NUMA '+value.get(n.id)}</title></g>})}
 </svg></div></section>})}</div>
 {!hostIds.length&&<div className="inline-empty">No selected compute devices.</div>}
 {pairs.filter(p=>owners.get(p.gpu)!==owners.get(p.nic)).map(p=><p className="numa-note" key={p.connection_id||p.gpu+p.nic}>Unresolved cross-host pair: {p.gpu} / {p.nic}</p>)}
 <div className="numa-note"><span>Locality is evidence-resolved and scoped to each host. Missing or conflicting evidence stays unresolved. Traces are illustrative, not measured traffic.</span>{finding&&inspect?<button className="text-action" onClick={()=>inspect(finding.requirement_id!)}>Policy: {finding.status} <ArrowUpRight size={12}/></button>:<span>{finding?'Policy: '+finding.status:'Locality policy not enabled'}</span>}</div>
 </div>
}
export function CongestionDiagnostics({b,findings,inspect}:{b:Bundle;findings:Finding[];inspect:(id:string)=>void}){
 const f=findings.filter(x=>x.requirement_id?.startsWith('network.congestion.')&&!x.requirement_id.endsWith('.scope'));
 if(!f.length)return null;
 const p=b.report.assessment.policy_result.evidence_report;
 const n=b.report.workload_policy?.workload.network as {congestion?:Record<string,unknown>}|undefined;
 const fields=[['roce_ecn_marked_rate','max_ecn_marked_per_second','ECN marking','/s'],['host_max_queue_occupancy_bytes','max_queue_occupancy_bytes','Queue occupancy','bytes'],['roce_cnp_ignored_rate','max_cnp_ignored_per_second','Ignored CNP','/s'],['interface_rx_drop_rate','max_rx_drops_per_second','RX drops','/s']];
 const rows=fields.map(([attribute,field,label,unit])=>{
 const finding=f.find(x=>x.requirement_id==='network.congestion.'+attribute);
 const applicable=new Set(p.results.filter(c=>c.attribute===attribute&&c.status==='CONSISTENT').flatMap(c=>c.applicable_evidence_ids));
 const numbers=p.provenance.filter(r=>finding?.evidence_ids.includes(r.original.id)&&applicable.has(r.original.id)&&r.normalized_value!==null&&Number.isFinite(Number(r.normalized_value))).map(r=>Number(r.normalized_value));
 return {attribute,label,unit,finding,max:numbers.length?Math.max(...numbers):null,limit:n?.congestion?.[field]};
 });
 const failed=f.filter(x=>x.status==='FAIL'), warning=f.filter(x=>x.status==='WARNING'), unresolved=f.filter(x=>x.status==='UNKNOWN'),thresholdFailures=rows.some(r=>r.finding?.status==='FAIL'&&typeof r.limit==='number'&&r.max!==null&&r.max>r.limit);
 return <section className="work-panel congestion-panel"><div className="panel-header"><div className="panel-title"><Activity size={16}/><h2>Congestion diagnostics</h2></div><span className="muted">{b.report.synthetic?'Synthetic evidence':'Local evidence'}</span></div><div className="diagnostic-grid">
 <div><h3>Observed</h3><p>Maximum applicable host-port observations</p>{rows.map(r=><div className="diagnostic-metric" key={r.attribute}><span>{r.label}</span><b>{r.max===null?(r.finding?'No applicable evidence':'Not assessed'):r.max.toLocaleString()+' '+r.unit}{typeof r.limit==='number'&&<small>Limit {r.limit.toLocaleString()} {r.unit}</small>}</b></div>)}</div>
 <div><h3 className={failed.length?'tone-bad':warning.length||unresolved.length?'tone-warn':''}>{failed.length?'Policy failure':'Policy outcome'}</h3><p>{failed.length?'Configured policy requirement exceeded or unmet.':warning.length||unresolved.length?'Evidence or advisory requirements need review.':'Evaluated congestion requirements passed.'}</p>{[...failed,...warning,...unresolved].map(x=><button key={x.requirement_id} className="diagnostic-link" onClick={()=>inspect(x.requirement_id!)}>{x.requirement_id!.split('.').at(-1)?.replaceAll('_',' ')} <ArrowUpRight size={12}/></button>)}</div>
 <div><h3>Hypothesis</h3><p>{thresholdFailures?'Potential congestion affecting collective communication. Validate with time-aligned telemetry and NCCL measurements.':'No collective-performance conclusion can be drawn from these records alone.'}</p><small>Not a confirmed root cause or measured workload impact.</small></div>
 </div></section>
}
