import React,{useEffect,useRef,useState} from 'react';
import {createRoot} from 'react-dom/client';
import {AlertTriangle,X} from 'lucide-react';
let active=false;
export function confirmAction(message,{title='Confirm administrative action',label='Confirm'}={}) {
 if(active)return Promise.resolve(false);
 active=true;
 const previous=document.activeElement;
 const host=document.createElement('div');document.body.appendChild(host);
 const root=createRoot(host);
 return new Promise(resolve=>{
  let settled=false;
  const finish=value=>{if(settled)return;settled=true;active=false;root.unmount();host.remove();previous?.focus?.();resolve(value)};
  root.render(<Confirmation message={message} title={title} label={label} finish={finish}/>);
 });
}
function Confirmation({message,title,label,finish}){
 const form=useRef(null),cancel=useRef(null),[ack,setAck]=useState(false);
 useEffect(()=>{cancel.current?.focus();const key=e=>{if(e.key==='Escape'){e.preventDefault();finish(false)}if(e.key==='Tab'){const nodes=[...form.current.querySelectorAll('button:not(:disabled),input:not(:disabled)')];if(e.shiftKey&&document.activeElement===nodes[0]){e.preventDefault();nodes.at(-1)?.focus()}else if(!e.shiftKey&&document.activeElement===nodes.at(-1)){e.preventDefault();nodes[0]?.focus()}}};document.addEventListener('keydown',key);return()=>document.removeEventListener('keydown',key)},[finish]);
 return <div className="modal-backdrop" style={{zIndex:10000}} onMouseDown={e=>{if(e.target===e.currentTarget)finish(false)}}><form ref={form} className="modal merchant-review-modal" role="dialog" aria-modal="true" aria-labelledby="confirm-action-title" onSubmit={e=>{e.preventDefault();if(ack)finish(true)}}><div className="modal-heading"><div><div className="eyebrow">KRIYA360 / ACCOUNT MANAGEMENT</div><h2 id="confirm-action-title"><AlertTriangle size={22}/> {title}</h2></div><button type="button" className="icon-btn" aria-label="Close confirmation" onClick={()=>finish(false)}><X size={20}/></button></div><p>{message}</p><label style={{display:'flex',gap:10,alignItems:'center',margin:'18px 0'}}><input type="checkbox" checked={ack} onChange={e=>setAck(e.target.checked)}/> I understand and want to continue.</label><div className="modal-footer"><button ref={cancel} type="button" className="btn secondary" onClick={()=>finish(false)}>Cancel</button><button type="submit" className="btn primary" style={{background:'#b42318',borderColor:'#b42318'}} disabled={!ack}>{label}</button></div></form></div>;
}
