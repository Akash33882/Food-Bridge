import {useEffect, useRef, useState} from 'react';
import {Link} from 'react-router-dom';
import {AlertCircle, ArrowUpRight, Clock3, HandHeart, MapPin, Package, X} from 'lucide-react';
import {label} from './api';

export function useResource(api, path) {
  const [version, refresh] = useState(0);
  const [state, setState] = useState({loading: true, error: '', data: null});
  useEffect(() => {
    let active = true;
    if (!path) {
      setState({loading: false, error: '', data: null});
      return;
    }
    setState({loading: true, error: '', data: null});
    api(path).then(data => {
      if (active) setState({loading: false, error: '', data});
    }).catch(error => {
      if (active) setState({loading: false, error: error.message, data: null});
    });
    return () => { active = false; };
  }, [api, path, version]);
  return {...state, refresh: () => refresh(value => value + 1)};
}

export function Load({resource, children}) {
  if (resource.loading) return <div className="panel state" role="status">Loading…</div>;
  if (resource.error) return <div className="notice error" role="alert"><AlertCircle size={17}/><span>{resource.error}</span><button className="text-link" onClick={resource.refresh}>Try again</button></div>;
  return children(resource.data);
}

export function Empty({title, text, Icon = Package}) {
  return <div className="panel state"><span className="step-icon"><Icon size={23}/></span><h3>{title}</h3>{text && <p>{text}</p>}</div>;
}

export function Heading({title, text, children}) {
  return <header className="page-head"><div><h1>{title}</h1>{text && <p>{text}</p>}</div>{children}</header>;
}

export function Status({value}) {
  return <span className={'status status-' + value.toLowerCase().replaceAll(' ', '-')}>{value.includes(' ') ? value : label(value)}</span>;
}

export function Countdown({deadline}) {
  const [now, setNow] = useState(Date.now);
  useEffect(() => {
    const timer = setInterval(() => setNow(Date.now()), 1000);
    return () => clearInterval(timer);
  }, []);
  const seconds = Math.max(0, Math.ceil(deadline - now / 1000));
  const hours = Math.floor(seconds / 3600);
  const minutes = Math.floor(seconds % 3600 / 60);
  return <span className="countdown"><Clock3 size={15}/>{seconds === 0 ? 'Deadline passed' : hours > 0 ? `${hours}h ${minutes}m left` : `${minutes}m ${String(seconds % 60).padStart(2, '0')}s left`}</span>;
}

export function DonationCards({rows, empty = 'No donations to show', discover = false}) {
  if (!rows.length) return <Empty title={empty} text={discover ? 'Try a different filter or check back for fresh listings.' : undefined}/>;
  return <div className="donation-grid">{rows.map(item => <article className="panel donation-card" key={item.id}>
    <div className="card-top"><span className="step-icon"><HandHeart size={22}/></span><Status value={discover ? item.urgency : item.status}/></div>
    <h3>{item.name}</h3>
    <p>{item.category} · {item.servings} estimated servings</p>
    <p className="inline-icon"><MapPin size={16}/>{item.locality}{item.distance_km !== null && ` · ${item.distance_km} km`}</p>
    <div className="card-bottom">{['AVAILABLE', 'ACCEPTED'].includes(item.status) ? <Countdown deadline={item.deadline}/> : <span/>}<Link aria-label={`View ${item.name}`} to={`/app/donations/${item.id}`} className="text-link">View details <ArrowUpRight size={16}/></Link></div>
  </article>)}</div>;
}

export function Modal({title, children, onClose}) {
  const dialog = useRef(null);
  useEffect(() => {
    dialog.current.showModal();
  }, []);
  return <dialog ref={dialog} className="dialog" onCancel={event => {event.preventDefault(); onClose();}} aria-labelledby="dialog-title">
    <div className="dialog-head"><h2 id="dialog-title">{title}</h2><button className="icon-btn" aria-label="Close dialog" onClick={onClose}><X size={20}/></button></div>
    {children}
  </dialog>;
}
