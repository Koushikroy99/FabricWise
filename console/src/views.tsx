import React,{useState} from 'react';
import {ChevronRight,ChevronLeft,FileCode,ShieldCheck,Info,Search} from 'lucide-react';
import type {Bundle} from './types';

const formatKey=(key:string)=>key.replaceAll('_',' ').replaceAll('.',' · ').replace(/^./,s=>s.toUpperCase());
const formatVal=(v:unknown,key:string)=>{
 if(v===null||v===undefined)return 'Not specified';
 if(typeof v==='boolean')return v?'Enabled':'Disabled';
 if(typeof v==='number'&&key.endsWith('_bytes'))return (v/1073741824).toLocaleString()+' GiB';
 if(typeof v==='number'&&key.endsWith('_bps'))return (v/1e9).toLocaleString()+' Gbps';
 if(typeof v==='number'&&key.endsWith('_seconds'))return v.toLocaleString()+' s';
 return String(v);
};
function flat(v:unknown,base=''): {path:string;value:unknown}[]{
 if(v!==null&&typeof v==='object'&&!Array.isArray(v)){const e=Object.entries(v);return e.length?e.flatMap(([k,v])=>flat(v,base?base+'.'+k:k)):[{path:base,value:'{}'}]}
 if(Array.isArray(v)){if(v.every(x=>x===null||typeof x!=='object'))return[{path:base,value:v}];return v.flatMap((x,i)=>flat(x,base+'['+i+']'))}
 return [{path:base,value:v}];
}
const titles:Record<string,string>={compute:'Compute requirements',network:'Network requirements',evidence_requirements:'Evidence requirements',scope:'Policy scope',classifications:'Requirement classifications'};
export function PolicyView({b}:{b:Bundle}){
 const policy=b.report.workload_policy?.workload;
 const groups=policy?Object.entries(policy).filter(([,v])=>v!==null&&typeof v==='object'):[];
 const [section,setSection]=useState(groups[0]?.[0]||'overview'),[filter,setFilter]=useState('');
 if(!policy)return <div className="inline-empty">No workload policy supplied.</div>;
 const group=groups.find(([k])=>k===section);
 const data=section==='overview'?Object.entries(policy).filter(([,v])=>v===null||typeof v!=='object').map(([path,value])=>({path,value})):flat(group?.[1]);
 const rows=data.filter(r=>r.path.toLowerCase().includes(filter.toLowerCase())||JSON.stringify(r.value)?.toLowerCase().includes(filter.toLowerCase()));
 return <div className="policy-workbench">
 <aside className="policy-nav" aria-label="Policy sections"><div className="panel-header"><div className="panel-title"><ShieldCheck size={15}/><h2>Policy document</h2></div></div><button className={section==='overview'?'selected':''} onClick={()=>{setSection('overview');setFilter('')}}><span>Overview</span><ChevronRight size={13}/></button>{groups.map(([k,v])=><button className={section===k?'selected':''} key={k} onClick={()=>{setSection(k);setFilter('')}}><span>{titles[k]||formatKey(k)}</span><small>{flat(v).length}</small><ChevronRight size={13}/></button>)}</aside>
 <section className="policy-content"><div className="panel-header"><div className="panel-title"><h2>{section==='overview'?'Overview':titles[section]||formatKey(section)}</h2><span className="panel-count">{data.length} fields</span></div><span className="muted">Read-only</span></div><div className="policy-search"><label className="search"><Search size={14}/><input aria-label="Filter policy fields" placeholder="Filter fields" value={filter} onChange={e=>setFilter(e.target.value)}/></label></div>
 <div className="tablewrap"><table><thead><tr><th>Policy field</th><th>Configured value</th></tr></thead><tbody>{rows.map(({path,value})=><tr key={path}><td><span className="policy-path mono">{path}</span></td><td>{Array.isArray(value)?value.length?<span className="value-chips">{value.map((v,i)=><span key={i}>{formatVal(v,path)}</span>)}</span>:<span className="muted">Empty list</span>:<span className={value===null?'muted':typeof value==='boolean'?'bool-value':''}>{formatVal(value,path)}</span>}</td></tr>)}</tbody></table>{!rows.length&&<div className="inline-empty">No matching policy fields.</div>}</div></section>
 </div>
}

function highlight(line:string,format:string){
 if(format!=='JSON')return line;
 const parts=line.split(/("(?:[^"\\]|\\.)*"(?=\s*:)|"(?:[^"\\]|\\.)*"|\b(?:true|false|null)\b|-?\b\d+(?:\.\d+)?(?:[eE][+-]?\d+)?\b)/g);
 return parts.map((p,i)=><span key={i} className={i%2===0?'':p.startsWith('"')?(parts[i+1]?.trim().startsWith(':')?'code-key':'code-string'):/^(true|false|null)$/.test(p)?'code-bool':'code-num'}>{p}</span>)
}
export function ReportDocument({b,format,content}:{b:Bundle;format:string;content:string}){
 const a=b.report.assessment;const lines=content.split('\n');const [offset,setOffset]=useState(0);const pageSize=600;const [jump,setJump]=useState('1'); const move=(next:number)=>{const n=Math.max(0,Math.min(lines.length-1,next));setOffset(n);setJump(String(n+1));};
 return <div className="report-workbench">
 <section className="report-document"><div className="panel-header"><div className="panel-title"><FileCode size={15}/><h2>{b.id}.{format==='JSON'?'json':format==='Markdown'?'md':'txt'}</h2></div><div className="report-controls"><span className="mono muted">{(offset+1).toLocaleString()}–{Math.min(offset+pageSize,lines.length).toLocaleString()} / {lines.length.toLocaleString()}</span><button className="icon" disabled={offset===0} aria-label="Previous report lines" onClick={()=>move(offset-pageSize)}><ChevronLeft size={15}/></button><button className="icon" disabled={offset+pageSize>=lines.length} aria-label="Next report lines" onClick={()=>move(offset+pageSize)}><ChevronRight size={15}/></button><form onSubmit={e=>{e.preventDefault();const n=Number(jump);if(Number.isInteger(n)&&n>0)move(n-1)}} className="line-jump"><input type="number" min="1" max={lines.length} aria-label="Jump to report line" value={jump} onChange={e=>setJump(e.target.value)}/><button className="button secondary" type="submit">Go</button></form></div></div>
 <div className="code-scroll" key={offset} tabIndex={0} aria-label={format+' report content'}><pre className="code-lines">{lines.slice(offset,offset+pageSize).map((line,i)=><div key={i} className="code-line"><span className="line-number" aria-hidden="true">{offset+i+1}</span><code>{highlight(line,format)||' '}</code></div>)}</pre></div></section>
 <aside className="report-metadata"><div className="panel-header"><div className="panel-title"><Info size={15}/><h2>Report details</h2></div></div><dl>
 <dt>Assessment</dt><dd>{b.name}</dd><dt>Workload</dt><dd className="mono">{a.workload_id}</dd><dt>Readiness</dt><dd>{a.overall_readiness.replaceAll('_',' ')}</dd><dt>Schema</dt><dd>{b.report.report_schema_version}</dd><dt>Evaluated at</dt><dd className="mono">{a.evaluated_at}</dd><dt>Source</dt><dd>{b.report.synthetic?'Synthetic snapshot':'Local input'}</dd><dt>Format</dt><dd>{format}</dd></dl><div className="context-note"><ShieldCheck size={15}/><small>Resource IDs and source metadata are included. Raw evidence values are omitted.</small></div></aside>
 </div>
}
