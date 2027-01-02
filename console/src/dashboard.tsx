import React,{useState,useEffect} from 'react';
import {ArrowUpRight, ArrowRight, CheckCircle2, AlertCircle, AlertTriangle, HelpCircle, Network, Cpu, Server, Cable, Layers3, ShieldCheck, ScanLine, Radio, ChevronRight, FileText, Box, Activity, GitBranch} from 'lucide-react';
import {EvidenceCoverage,CompareAssessments,QualificationEvidence} from './product-workspace';
import {AcceleratorInventory} from './beta-workspace';
import {NumaTopology,FlowToggle,CongestionDiagnostics} from './topology-intelligence';
import {DeviceGlyph,deviceKind} from './device-glyph';
import type {Bundle, Finding, Claim, Provenance} from './types';

const categories=[{key:'PASS',label:'Passed',tone:'good',icon:CheckCircle2},{key:'FAIL',label:'Failed',tone:'bad',icon:AlertCircle},{key:'WARNING',label:'Warnings',tone:'warn',icon:AlertTriangle},{key:'UNKNOWN',label:'Unknown',tone:'unknown',icon:HelpCircle}];
const name=(f:Finding)=>f.requirement_id||f.rule_id;
export const friendly=(f:Finding)=> {
 const k=name(f);
 const labels:Record<string,string>={'network.speed':'Negotiated link speed','network.operational_connectivity':'Operational connectivity','compute.memory_capacity':'GPU memory capacity','compute.memory_available':'Available GPU memory','compute.allocatable':'GPU allocation evidence','cross.gpu_nic':'GPU-to-NIC relationship','network.affinity.same_numa':'GPU-to-NIC NUMA locality',
 'network.roce_v2.scope':'RoCEv2 fabric scope',
 'network.roce_v2.roce_dscp_priority':'RoCEv2 DSCP-to-priority mapping',
 'network.roce_v2.roce_pfc_state':'RoCEv2 priority flow control (PFC)',
 'network.roce_v2.roce_ecn_state':'RoCEv2 ECN state',
 'network.roce_v2.roce_mtu':'RoCEv2 port MTU',
 'network.infiniband.scope':'InfiniBand fabric scope',
 'network.infiniband.ib_port_state':'InfiniBand port state',
 'network.infiniband.ib_active_mtu':'InfiniBand active MTU',
 'network.infiniband.ib_subnet_manager_state':'InfiniBand subnet manager',
 'network.congestion.scope':'Congestion evidence scope',
 'network.congestion.dcqcn_state':'DCQCN enablement evidence',
 'network.congestion.roce_ecn_marked_rate':'ECN-marked RoCE packet rate',
 'network.congestion.roce_cnp_ignored_rate':'Ignored CNP rate',
 'network.congestion.roce_cnp_sent_rate':'Sent CNP rate',
 'network.congestion.roce_cnp_handled_rate':'Handled CNP rate',
 'network.congestion.interface_rx_drop_rate':'Interface RX drop rate','network.congestion.host_max_queue_occupancy_bytes':'Host queue occupancy'};
 if(labels[k])return labels[k];
 if(k.includes('shared_failure_domain'))return 'Shared failure domain';
 if(k.includes('reduced_redundancy'))return 'Reduced redundancy';
 if(k.includes('risk.'))return 'Infrastructure risk · '+k.split(':')[0].split('.').pop()?.replaceAll('_',' ');
 return k.replaceAll('_',' ').replaceAll('.',' · ').replace(/^./,s=>s.toUpperCase());
};
const verdictText:Record<string,{heading:string;sub:string;tone:string;Icon:typeof CheckCircle2}>={
 READY:{heading:'Ready for allocation',sub:'All mandatory checks passed.',tone:'good',Icon:CheckCircle2},
 NOT_READY:{heading:'Not ready',sub:'Mandatory requirements failed.',tone:'bad',Icon:AlertCircle},
 INDETERMINATE:{heading:'Indeterminate',sub:'Mandatory requirements remain unresolved.',tone:'warn',Icon:HelpCircle}
};
type Props={selectedResource?:string;b:Bundle;bundles:Bundle[];findings:Finding[];claims:Claim[];provenance:Provenance[];open:(id:string)=>void;showFindings:(status?:string)=>void;inspect:(id:string)=>void;infrastructure:(id?:string)=>void;showEvidence:()=>void;reports:()=>void;assessments:(status?:string)=>void;showAllocation:()=>void};
function FabricMap({b,provenance,findings,select}:{b:Bundle;provenance:Provenance[];findings:Finding[];select:(id:string)=>void}){
 const [flow,setFlow]=useState(true);
 const allGroups=[{name:'SPINE',nodes:b.nodes.filter(n=>n.type==='Switch'&&n.attributes.role==='spine')},{name:b.nodes.some(n=>n.type==='Switch'&&n.attributes.role==='spine')?'LEAF':'RAIL SWITCHES',nodes:b.nodes.filter(n=>n.type==='Switch'&&n.attributes.role!=='spine')},{name:'ADAPTERS',nodes:b.nodes.filter(n=>n.type==='NetworkAdapter')}].filter(g=>g.nodes.length);
 const owner=new Map(b.nodes.filter(n=>n.type==='NetworkPort').map(n=>[n.id,String(n.attributes.owner_id)]));
 const leafOrder=new Map(b.nodes.filter(n=>n.type==='Switch').map((n,i)=>[n.id,i]));
 const attached=new Map<string,number>();for(const e of b.edges.filter(e=>e.relationship==='physical')){const x=owner.get(e.source),y=owner.get(e.target);if(x&&y){if(leafOrder.has(x))attached.set(y,leafOrder.get(x)!);if(leafOrder.has(y))attached.set(x,leafOrder.get(y)!);}}
 const groups=allGroups.map(g=>({...g,nodes:(g.name==='ADAPTERS'?[...g.nodes].sort((a,z)=>(attached.get(a.id)??999)-(attached.get(z.id)??999)||a.id.localeCompare(z.id)):g.nodes).slice(0,6)}));
 const w=760, left=116, area=w-left-14, height=Math.max(180,groups.length*76+10);
 const pos=new Map<string,{x:number;y:number}>();
 groups.forEach((g,i)=>g.nodes.forEach((n,j)=>pos.set(n.id,{x:left+(j+.5)*area/g.nodes.length,y:36+i*76})));
 const ports=new Map(b.nodes.filter(n=>n.type==='NetworkPort').map(n=>[n.id,String(n.attributes.owner_id)]));
 const threshold=Number((b.report.workload_policy?.workload.network as {min_link_speed_bps?:number}|undefined)?.min_link_speed_bps);
 const speedFinding=findings.find(f=>name(f)==='network.speed'&&f.status==='FAIL');
 const below=new Set(provenance.filter(p=>speedFinding?.evidence_ids.includes(p.original.id)&&p.normalized_unit==='bits/sec'&&p.normalized_value!==null&&Number(p.normalized_value)<threshold).map(p=>p.original.resource_id));
 const down=new Set(b.report.assessment.policy_result.connectivity.flatMap(c=>(c as {observed_down_link_ids?:string[]}).observed_down_link_ids||[]));
 const edges=b.edges.filter(e=>e.relationship==='physical').map(e=>({...e,a:ports.get(e.source)||e.source,z:ports.get(e.target)||e.target})).filter(e=>pos.has(e.a)&&pos.has(e.z));
 const partial=allGroups.some(g=>g.nodes.length>6);
 const flagged=edges.filter(e=>below.has(e.source)||below.has(e.target)||down.has(e.link_id||''));
 const measured=(e:typeof edges[number])=>provenance.filter(p=>speedFinding?.evidence_ids.includes(p.original.id)&&[e.source,e.target].includes(p.original.resource_id)&&p.normalized_unit==='bits/sec'&&p.normalized_value!==null&&Number(p.normalized_value)<threshold).map(p=>Number(p.normalized_value)/1e9);
 return <div className="fabric-visual">
 <div className={'map-grid '+(flow?'flow-on':'flow-off')}>{!groups.length?<div className="empty">No modeled fabric devices available.</div>:<svg viewBox={`0 0 ${w} ${height}`} role="group" aria-label="Modeled fabric topology, select devices and links to inspect">
 {groups.map((g,i)=><g key={g.name}><text x="12" y={40+i*76} className="map-lane">{g.name}</text><line x1="116" y1={65+i*76} x2="746" y2={65+i*76} className="map-lane-line"/></g>)}
 {edges.map((e,i)=>{let p=pos.get(e.a)!,q=pos.get(e.z)!;if(p.y>q.y)[p,q]=[q,p];const bad=flagged.includes(e),rid=e.link_id||e.source;const d=p.y===q.y?`M ${p.x} ${p.y+17} C ${p.x} ${p.y+46}, ${q.x} ${q.y+46}, ${q.x} ${q.y+17}`:`M ${p.x} ${p.y+17} C ${p.x} ${(p.y+q.y)/2}, ${q.x} ${(p.y+q.y)/2}, ${q.x} ${q.y-17}`;return <g key={i} className={'map-edge '+(bad?'flagged':'')} role="button" tabIndex={0} aria-label={'Inspect link '+rid} onClick={()=>select(rid)} onKeyDown={ev=>{if(ev.key==='Enter'||ev.key===' '){ev.preventDefault();select(rid)}}}><path d={d} className="edge-hit"/><path d={d} className="edge-line cable-line"/><path d={d} className="cable-trace" aria-hidden="true"/>{bad&&<circle cx={(p.x+q.x)/2} cy={(p.y+q.y)/2} r="3.7"/>}<title>{rid} {bad?'· referenced below-target speed or observed DOWN':''}</title></g>})}
 {flagged.length===1&&measured(flagged[0]).length>0&&(()=>{const e=flagged[0],p=pos.get(e.a)!,q=pos.get(e.z)!;return <g transform={`translate(${(p.x+q.x)/2+8} ${(p.y+q.y)/2-12})`} className="speed-annotation" pointerEvents="none"><rect x="0" y="-2" width="60" height="16" rx="3"/><text x="5" y="9">{Math.min(...measured(e))} Gbps</text></g>})()}
 {groups.flatMap(g=>g.nodes.map(n=>{const p=pos.get(n.id)!;const bad=[...below].some(id=>ports.get(id)===n.id)||flagged.some(e=>down.has(e.link_id||'')&&(e.a===n.id||e.z===n.id));return <g key={n.id} className={'map-device '+(bad?'flagged':'')} transform={`translate(${p.x-51} ${p.y-17})`} role="button" tabIndex={0} aria-label={'Inspect device '+n.id} onClick={()=>select(n.id)} onKeyDown={ev=>{if(ev.key==='Enter'||ev.key===' '){ev.preventDefault();select(n.id)}}}><rect width="102" height="34" rx="3" className="device-base"/><DeviceGlyph device={n} x={6} y={7} size={22}/><text x="29" y="20">{n.id.length>13?n.id.slice(0,11)+'…':n.id}</text><title>{n.id} · {deviceKind(n)}</title></g>}))}
 </svg>}</div>
 <div className="map-legend"><span><i className="line-key"/>Declared cable</span>{flagged.length>0&&<span className="flagged-key"><i className="line-key"/>Referenced issue</span>}<span className="map-caveat">{partial?'Subset · open full map':'Port-owner projection'} · not live reachability</span><FlowToggle enabled={flow} change={setFlow}/></div></div>
}
function SpeedEvidence({b,findings,provenance,inspect}:{b:Bundle;findings:Finding[];provenance:Provenance[];inspect:(id:string)=>void}){
 const f=findings.find(f=>name(f)==='network.speed');
 const required=Number((b.report.workload_policy?.workload.network as {min_link_speed_bps?:number}|undefined)?.min_link_speed_bps);
 const obs=provenance.filter(p=>f?.evidence_ids.includes(p.original.id)&&p.normalized_unit==='bits/sec'&&p.normalized_value!==null&&Number.isFinite(Number(p.normalized_value)));
 const vals=new Map<number,number>();for(const p of obs){const v=Number(p.normalized_value)/1e9;vals.set(v,(vals.get(v)||0)+1)}
 const sorted=[...vals.entries()].sort((a,b)=>a[0]-b[0]);const min=sorted[0]?.[0];
 return <section className="dash-card speed-card"><div className="dash-card-head"><div><h2>Link speed evidence</h2><small>Normalized referenced records</small></div>{f&&<button className="card-link" onClick={()=>inspect(name(f))} aria-label="Inspect speed evidence"><ArrowUpRight size={15}/></button>}</div>
 {sorted.length?<><div className="speed-summary"><div><span>Lowest recorded</span><strong className={min<required/1e9&&f?.status==='FAIL'?'tone-bad':''}>{min.toLocaleString()} <small>Gbps</small></strong></div>{Number.isFinite(required)&&<div className="target"><span>Policy minimum</span><strong>{(required/1e9).toLocaleString()} <small>Gbps</small></strong></div>}</div><div className="speed-bars">{sorted.map(([v,n])=><div className="speed-row" key={v}><span>{v} Gbps</span><div className="speed-track"><i className={v<required/1e9&&f?.status==='FAIL'?'bad':'normal'} style={{width:n/obs.length*100+'%'}}/></div><b>{n}</b></div>)}</div><small>{obs.length} referenced records · not a throughput measurement</small></>:<div className="dash-empty"><Radio size={23}/><p>No referenced negotiated-speed records for this policy.</p></div>}</section>
}
function AllocationMap({b,select}:{b:Bundle;select:(id:string)=>void}){
 const a=b.report.assessment.allocation;
 const ids=new Set([...a.gpu_ids,...a.node_ids,...a.nic_ids,...a.fabric_ids]);
 const nodes=b.nodes.filter(n=>ids.has(n.id));
 const attached=(id:string)=>nodes.filter(n=>n.attributes.node_id===id);
 const remaining=nodes.filter(n=>!a.node_ids.includes(n.id)&&!a.node_ids.includes(String(n.attributes.node_id)));
 const render=(n:typeof nodes[number])=><button key={n.id} className="allocation-device" onClick={()=>select(n.id)}>{n.type==='GPU'?<Cpu size={16}/>:n.type==='NetworkAdapter'?<Radio size={16}/>:<Network size={16}/>}<span>{n.id}<small>{n.type==='GPU'&&n.attributes.memory_bytes?Number(n.attributes.memory_bytes)/1073741824+' GiB installed':n.type}</small></span><ChevronRight size={14}/></button>;
 return <div className="allocation-map">{a.node_ids.length? a.node_ids.map(id=><div className="allocation-host" key={id}><button className="host-header" onClick={()=>select(id)}><Server size={16}/><b>{id}</b><small>{attached(id).length} selected devices</small><ArrowUpRight size={13}/></button><div className="host-devices">{attached(id).map(render)}</div></div>):<div className="inline-empty">No compute nodes selected.</div>}{remaining.length>0&&<div className="host-devices">{remaining.map(render)}</div>}</div>
}
function CheckChart({findings,bundles,compare,open,inspect}:{findings:Finding[];bundles:Bundle[];compare:boolean;open:(id:string)=>void;inspect:(id:string)=>void}){
 const groups=Array.from(new Set(findings.map(f=>name(f).split('.')[0]))).sort();
 const items=compare?bundles.map(b=>({label:b.name,id:b.id,counts:b.report.assessment.summary_counts})):groups.map(g=>({label:g.replaceAll('_',' ').replace(/^./,c=>c.toUpperCase()),id:g,counts:findings.filter(f=>name(f).split('.')[0]===g).reduce<Record<string,number>>((acc,f)=>({...acc,[f.status]:(acc[f.status]||0)+1}),{})}));
 const max=Math.max(1,...items.map(r=>Object.values(r.counts).reduce((x,y)=>x+y,0)));
 return <div className="check-chart"><div className="chart-legend">{categories.map(c=><span key={c.key}><i className={'status-dot '+c.tone}/>{c.label}</span>)}</div>
 <div className="chart-axis"><span>0</span><span>{Math.round(max/2)}</span><span>{max} checks</span></div>
 {items.map(item=><div className="chart-row" key={item.id}><div className="chart-row-name">{compare?<button className="link" onClick={()=>open(item.id)}>{item.label}<ChevronRight size={13}/></button>:<span>{item.label}</span>}</div><div className="chart-track">{categories.map(c=>{const n=item.counts[c.key]||0;return n>0?<button key={c.key} className={'chart-segment '+c.tone} title={item.label+' · '+c.label+': '+n} aria-label={item.label+' '+c.label+' '+n+' checks'} style={{width:n/max*100+'%'}} onClick={()=>{if(compare)open(item.id);else {const f=findings.find(f=>name(f).split('.')[0]===item.id&&f.status===c.key);if(f)inspect(name(f))}}}>{n}</button>:null})}</div><b>{Object.values(item.counts).reduce((x,y)=>x+y,0)}</b></div>)}
 <div className="chart-note">{compare?'Snapshot comparison · different workload policies and check totals; not a time series.':'Counts by requirement family · select a segment to inspect a matching finding.'}</div></div>
}
export default function Dashboard({b,bundles,findings,claims,provenance,open,showFindings,inspect,infrastructure,showEvidence,reports,assessments,showAllocation,selectedResource}:Props){
 const a=b.report.assessment;const counts=a.summary_counts;const total=Object.values(counts).reduce((x,y)=>x+y,0);
 const state=verdictText[a.overall_readiness]||{heading:a.overall_readiness,sub:'Check assessment details.',tone:'unknown',Icon:HelpCircle};const Icon=state.Icon;
 const mandatory=findings.filter(f=>f.classification==='MANDATORY'&&(f.status==='FAIL'||f.status==='UNKNOWN')).sort((x,y)=>(x.status==='FAIL'?0:1)-(y.status==='FAIL'?0:1));
 const others=findings.filter(f=>f.classification!=='MANDATORY'&&f.status!=='PASS');const priorities=[...mandatory,...others];
 const ordered=[...priorities,...findings.filter(f=>!priorities.includes(f))];
 const allocation=[{label:'GPUs',value:a.allocation.gpu_ids.length,icon:Cpu},{label:'Nodes',value:a.allocation.node_ids.length,icon:Server},{label:'Adapters',value:a.allocation.nic_ids.length,icon:Radio},{label:'Fabrics',value:a.allocation.fabric_ids.length,icon:Network}];
 const resolutionCounts=Object.entries(claims.reduce<Record<string,number>>((acc,c)=>({...acc,[c.status]:(acc[c.status]||0)+1}),{})).sort((a,b)=>b[1]-a[1]);
 const initialMode=()=> 'All';
 const [mode,setMode]=useState(initialMode);
 useEffect(()=>setMode(initialMode()),[b.id]);
 const hasSpeed=findings.some(f=>name(f)==='network.speed');
 const shortTime=a.evaluated_at.replace('T',' ').replace('Z',' UTC');
 return <div className="control-overview">
 <div className="dashboard-heading"><div><h1>Readiness overview</h1><p>{b.name}<span className="bullet">/</span><span className="mono">{a.workload_id}</span></p></div><div className="head-actions"><button className="button secondary" onClick={reports}><FileText size={15}/> View report</button><button className="button primary" onClick={()=>open(b.id)}>Open assessment <ArrowRight size={15}/></button></div></div>
 <div className="overview-status">
 <div className="decision"><span className={'verdict-label '+state.tone}><Icon size={16}/>{state.heading}</span><span className="decision-sub">{state.sub} <span className="muted">{shortTime}</span></span></div>
 <div className="overview-checks"><div className="total-checks"><span>Policy & graph checks</span><b>{total}</b></div><div className="check-legend">{categories.map(c=><button key={c.key} onClick={()=>showFindings(c.key)} title={'View '+c.label.toLowerCase()}><span><i className={'status-dot '+c.tone}/>{c.label}</span><strong>{counts[c.key]||0}</strong></button>)}</div><div className="check-track" aria-label="Check distribution">{categories.map(c=><i key={c.key} className={c.tone} style={{width:(counts[c.key]||0)/Math.max(total,1)*100+'%'}} title={c.label+' '+(counts[c.key]||0)}/>)}</div></div>
 </div>
 <div className="overview-grid">
 <div className="overview-main">
 <section className="work-panel map-panel">
  <div className="panel-header"><div className="panel-title"><Network size={16}/><h2>{mode==='Checks'?'Checks by family':mode==='Compare'?'Snapshot comparison':mode==='Accelerators'?'Accelerator intelligence':mode==='NUMA'?'NUMA topology':mode==='Allocation'?'Candidate allocation':'Fabric topology'}</h2></div><div className="panel-actions"><div className="switcher">{['All','Fabric','NUMA','Accelerators','Allocation','Checks','Compare'].map(m=><button key={m} className={mode===m?'active':''} onClick={()=>setMode(m)}>{m}</button>)}</div><button className="icon" title="Explore infrastructure" aria-label="Explore infrastructure" onClick={()=>infrastructure()}><ArrowUpRight size={15}/></button></div></div>
  {['All','Fabric','Allocation'].includes(mode)&&<div className="map-meta"><span><b>{mode!=='Allocation'?b.nodes.filter(n=>n.type==='Switch').length:a.allocation.node_ids.length}</b> {mode!=='Allocation'?'switches':'compute nodes'}</span><span><b>{mode!=='Allocation'?b.edges.filter(e=>e.relationship==='physical').length:a.allocation.gpu_ids.length}</b> {mode!=='Allocation'?'physical links':'selected GPUs'}</span><span className="muted">{mode!=='Allocation'?'Entire modeled snapshot':'Candidate allocation only'}</span></div>}
  {(mode==='Fabric'||mode==='All')?<FabricMap b={b} findings={findings} provenance={provenance} select={id=>infrastructure(id)}/>:mode==='Compare'?<CompareAssessments b={b} bundles={bundles} open={open}/>:mode==='Accelerators'?<AcceleratorInventory b={b} select={id=>infrastructure(id)}/>:mode==='NUMA'?<NumaTopology b={b} select={id=>infrastructure(id)} inspect={inspect} selected={selectedResource}/>:mode==='Allocation'?<AllocationMap b={b} select={id=>infrastructure(id)}/>:<CheckChart findings={findings} bundles={bundles} compare={mode==='Compare'} open={open} inspect={inspect}/>}
 </section>
 {mode==='All'&&<>
 <div className="overview-figure-grid"><section className="work-panel overview-numa"><div className="panel-header"><div className="panel-title"><GitBranch size={15}/><h2>NUMA & GPU-to-NIC locality</h2></div><button className="text-action" onClick={()=>setMode('NUMA')}>Expand <ArrowUpRight size={13}/></button></div><NumaTopology b={b} select={id=>infrastructure(id)} inspect={inspect} selected={selectedResource} compact/></section>
 <section className="work-panel"><div className="panel-header"><div className="panel-title"><Cpu size={15}/><h2>Accelerators</h2></div><button className="text-action" onClick={()=>setMode('Accelerators')}>Expand <ArrowUpRight size={13}/></button></div><AcceleratorInventory b={b} select={id=>infrastructure(id)} compact/></section><section className="work-panel"><div className="panel-header"><div className="panel-title"><Activity size={15}/><h2>Checks by family</h2></div><button className="text-action" onClick={()=>setMode('Checks')}>Expand <ArrowUpRight size={13}/></button></div><CheckChart findings={findings} bundles={bundles} compare={false} open={open} inspect={inspect}/></section></div>
 </>}
 <CongestionDiagnostics b={b} findings={findings} inspect={inspect}/>
 <section className="work-panel review-panel"><div className="panel-header"><div className="panel-title"><ClipboardIcon/><h2>Findings</h2><span className="panel-count">{total}</span></div><button className="text-action" onClick={()=>showFindings()}>View all <ChevronRight size={14}/></button></div>
 <div className="tablewrap preview-table"><table><thead><tr><th>Requirement</th><th>Classification</th><th className="numeric">Resources</th><th className="numeric">Evidence</th><th>Status</th><th></th></tr></thead><tbody>{ordered.slice(0,6).map(f=>{const status=categories.find(c=>c.key===f.status)||categories[3];return <tr key={name(f)} onClick={()=>inspect(name(f))}><td><button className="finding-link" onClick={e=>{e.stopPropagation();inspect(name(f))}}>{friendly(f)}</button><small>{f.rule_id} · {name(f).includes(':')?name(f).split(':').at(-1):name(f)}</small></td><td className="muted">{f.classification==='MANDATORY'?'Mandatory':'Advisory'}</td><td className="numeric">{f.resource_ids.length}</td><td className="numeric">{f.evidence_ids.length}</td><td><span className={'table-status '+status.tone}><i className={'status-dot '+status.tone}/>{f.status==='PASS'?'Pass':f.status==='FAIL'?'Fail':f.status==='WARNING'?'Warning':'Unknown'}</span></td><td><ChevronRight size={13}/></td></tr>})}</tbody></table>{!ordered.length&&<div className="inline-empty">No findings in this assessment.</div>}</div>
 </section>
 <QualificationEvidence b={b} inspect={inspect}/>
 <EvidenceCoverage b={b} show={showEvidence}/>
 <section className="work-panel snapshots-panel"><div className="panel-header"><div className="panel-title"><Layers3 size={16}/><h2>Assessment records</h2><span className="panel-count">{bundles.length}</span></div><button className="text-action" onClick={()=>assessments()}>Browse records <ChevronRight size={14}/></button></div><div className="tablewrap preview-table"><table><thead><tr><th>Workload</th><th>Readiness</th><th className="numeric">Checks</th><th></th></tr></thead><tbody>{bundles.slice(0,6).map(x=>{const aa=x.report.assessment;const v=verdictText[aa.overall_readiness];return <tr className={x.id===b.id?'active-record':''} key={x.id} onClick={()=>open(x.id)}><td><button className="finding-link" onClick={e=>{e.stopPropagation();open(x.id)}}>{x.name}</button><small>{aa.workload_id}</small></td><td><span className={'table-status '+(v?.tone||'unknown')}><i className={'status-dot '+(v?.tone||'unknown')}/>{v?.heading||aa.overall_readiness}</span></td><td className="numeric">{Object.values(aa.summary_counts).reduce((x,y)=>x+y,0)}</td><td><ChevronRight size={13}/></td></tr>})}</tbody></table></div></section>
 </div>
 <aside className="overview-aside" aria-label="Assessment context">
 <section className="context-section"><div className="context-title"><h2>Candidate allocation</h2><button className="icon" aria-label="View allocation details" onClick={showAllocation}><ArrowUpRight size={15}/></button></div><span className="context-id mono">{a.candidate_allocation_id}</span><div className="allocation-list">{allocation.map(item=><button key={item.label} onClick={showAllocation}><item.icon size={15} strokeWidth={1.7}/><span>{item.label}</span><b>{item.value}</b></button>)}</div><div className="context-foot"><Box size={13}/>{b.nodes.length} modeled resources <span>·</span> {b.edges.filter(e=>e.relationship==='physical').length} links</div></section>
 <section className="context-section"><div className="context-title"><h2>Investigation queue</h2><span className="panel-count">{priorities.length}</span></div><div className="context-issues"><span><i className="status-dot bad"/> {a.mandatory_failure_ids.length} failed</span><span><i className="status-dot unknown"/> {a.mandatory_unknown_ids.length} unresolved</span></div>{priorities.length?<div className="priority-list">{priorities.slice(0,3).map(f=>{const status=categories.find(c=>c.key===f.status)||categories[3];return <button className="priority-row" key={name(f)} onClick={()=>inspect(name(f))}><status.icon size={15} className={'tone-'+status.tone}/><span className="priority-text"><strong>{friendly(f)}</strong><small>{f.classification==='MANDATORY'?'Mandatory':'Advisory'} · {f.resource_ids.length} resources</small></span><ChevronRight size={13}/></button>})}</div>:<div className="cleared-state"><CheckCircle2 size={16}/><span>No outstanding findings</span></div>}<button className="text-action queue-footer" onClick={()=>showFindings()}>All {total} findings <ChevronRight size={14}/></button></section>
 {hasSpeed&&<SpeedEvidence b={b} findings={findings} provenance={provenance} inspect={inspect}/>}
 <section className="context-section"><div className="context-title"><h2>Evidence resolution</h2><button className="icon" aria-label="Explore evidence" onClick={showEvidence}><ArrowUpRight size={15}/></button></div><div className="evidence-stats"><div><b>{claims.length}</b><small>Evaluated claims</small></div><div><b>{provenance.length}</b><small>Referenced records</small></div></div><div className="claim-meter">{resolutionCounts.map(([s,n])=><i key={s} className={s==='CONSISTENT'?'good':s==='CONFLICTING'?'bad':s==='STALE'?'warn':'unknown'} style={{width:n/Math.max(claims.length,1)*100+'%'}} title={s+': '+n}/>)}</div><div className="resolution-list">{resolutionCounts.map(([s,n])=><button key={s} onClick={showEvidence}><i className={'status-dot '+(s==='CONSISTENT'?'good':s==='CONFLICTING'?'bad':s==='STALE'?'warn':'unknown')}/><span>{s.toLowerCase()}</span><b>{n}</b></button>)}</div><small>Evidence consistency is not hardware health.</small></section>

 <section className="context-section context-note"><ShieldCheck size={15}/><div><strong>Read-only snapshot</strong><small>{b.report.synthetic?'Synthetic evaluation.':'Local input evaluation.'} No live polling or device changes.</small></div></section>
 </aside>
 </div></div>
}
function ClipboardIcon(){return <Activity size={16}/>}
