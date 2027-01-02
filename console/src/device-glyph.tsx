import React from 'react';
import type {Resource} from './types';

// Original equipment silhouettes: fabric switch, port bank, adapter and GPU/server.
export function DeviceGlyph({device,x=0,y=0,size=20}:{device?:Resource;x?:number;y?:number;size?:number}){
 const role=device?.attributes.role,type=device?.type;
 return <svg x={x} y={y} width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.4" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" className="equipment-glyph">
 {type==='Switch'&&(role==='spine'||role==='core')?<><rect x="2" y="5" width="20" height="14" rx="2"/><path d="M5 10h14m-4-3 4 3-4 3M19 15H5m4-3-4 3 4 3"/></>:
 type==='Switch'?<><rect x="2" y="6" width="20" height="12" rx="2"/><path d="M5 9v4m4-4v4m4-4v4m4-4v4M5 15h12"/><circle cx="19" cy="15" r=".7" fill="currentColor"/></>:
 type==='NetworkAdapter'?<><path d="M4 4v16m0-15h15v13H4m15-9h3m-3 5h3M8 18v3m3-3v3m3-3v3"/><rect x="8" y="8" width="7" height="6" rx="1"/></>:
 type==='GPU'?<><rect x="3" y="5" width="18" height="14" rx="2"/><circle cx="10" cy="12" r="4"/><path d="M17 8v8M7 19v2m4-2v2m4-2v2"/></>:
 <><rect x="3" y="3" width="18" height="8" rx="2"/><rect x="3" y="13" width="18" height="8" rx="2"/><path d="M6 7h9M6 17h9"/><circle cx="18" cy="7" r=".6"/><circle cx="18" cy="17" r=".6"/></>}
 </svg>
}
export function deviceKind(n?:Resource){return n?.type==='Switch'?(n.attributes.role==='spine'?'Spine switch':n.attributes.role==='leaf'?'Leaf switch':String(n.attributes.role||'Fabric')+' switch'):n?.type==='NetworkAdapter'?'RDMA adapter':n?.type||'Device'}
