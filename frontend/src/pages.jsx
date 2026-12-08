import {lazy, Suspense, useEffect, useState} from 'react';
import {Link, useParams, useSearchParams} from 'react-router-dom';
import {ArrowRight, Bell, CheckCircle2, ClipboardCheck, HandHeart, Leaf, LayoutGrid, List, Map as MapIcon, MapPin, Plus, Scale, UsersRound} from 'lucide-react';
import {categories, dateTime, label} from './api';
import {Countdown, DonationCards, Empty, Heading, Load, Modal, Status, useResource} from './components';

const AreaMap = lazy(() => import('./map'));
const ImpactChart = lazy(() => import('./chart'));
const active = item => ['AVAILABLE', 'ACCEPTED', 'PICKED_UP'].includes(item.status);

function Metrics({data, admin = false, extended = false}) {
  const cards = [
    [HandHeart, 'Completed donations', data.completed],
    [UsersRound, 'Estimated servings', data.servings],
    [Scale, 'Food rescued', `${data.weight_kg} kg`],
    [ClipboardCheck, 'Completion rate', `${data.completion_rate}%`],
  ];
  if (admin && extended) cards.push([UsersRound, 'Active donors', data.active_donors], [UsersRound, 'Active verified NGOs', data.active_ngos]);
  if (extended) cards.push([LayoutGrid, 'Total listings', data.total_listings], [Leaf, 'Example CO₂e estimate', `${data.example_co2e_kg} kg`]);
  return <div className="metric-grid">{cards.map(([Icon, title, value]) => <div className="panel metric" key={title}><span className="step-icon"><Icon size={21}/></span><span>{title}</span><strong>{value}</strong></div>)}</div>;
}

export function Dashboard({api, user}) {
  const impact = useResource(api, '/impact');
  const admin = user.role === 'admin';
  const donor = user.role === 'donor';
  const listings = useResource(api, '/donations?view=' + (admin ? 'all' : donor ? 'mine' : 'discover'));
  const target = admin ? '/app/monitor' : donor ? '/app/listings' : '/app/discover';
  return <>
    <Heading title={admin ? 'Admin overview' : `Welcome, ${user.name}`} text={admin ? 'Monitor the platform, donation activity and NGO verifications.' : donor ? 'Manage your donations and see the food your community has shared.' : 'Find nearby surplus food and coordinate your collections.'}>
      <Link className="button primary" to={admin ? '/app/users?tab=verification' : donor ? '/app/new' : target}>{donor ? <Plus size={19}/> : null}{admin ? 'Review NGOs' : donor ? 'Create donation' : 'Discover donations'}{!donor && <ArrowRight size={17}/>}</Link>
    </Heading>
    {user.role === 'ngo' && user.verification !== 'APPROVED' && <div className="notice">Your NGO verification is <strong>{label(user.verification).toLowerCase()}</strong>. An administrator must approve your account before you can accept donations.</div>}
    <Load resource={impact}>{data => <Metrics data={data} admin={admin}/>}</Load>
    <div className="section-row"><h2>{admin ? 'Recent listings' : donor ? 'Active donations' : 'Available nearby'}</h2><Link className="text-link" to={target}>View all <ArrowRight size={17}/></Link></div>
    <Load resource={listings}>{rows => <DonationCards rows={(donor ? rows.filter(active) : rows).slice(0,3)} discover={!donor && !admin}/>}</Load>
  </>;
}

export function History({api, user, monitor = false}) {
  const [tab, setTab] = useState(monitor ? 'All' : 'Active');
  const data = useResource(api, '/donations?view=' + (monitor ? 'all' : 'mine'));
  const tabs = monitor ? ['All', 'Active', 'Expired', 'Completed'] : ['Active', 'History'];
  return <>
    <Heading title={monitor ? 'Donation monitoring' : user.role === 'ngo' ? 'My collections' : 'My donations'} text={monitor ? 'Review current, completed and expired food listings.' : 'Track active listings and review past activity.'}/>
    <div className="tabs" aria-label="Donation status filter">{tabs.map(item => <button key={item} onClick={() => setTab(item)} aria-pressed={tab === item}>{item}</button>)}</div>
    <Load resource={data}>{rows => <DonationCards rows={rows.filter(item => tab === 'All' || (tab === 'Active' && active(item)) || (tab === 'History' && !active(item)) || item.status === tab.toUpperCase())}/>}</Load>
  </>;
}

export function Discover({api, user}) {
  const [view, setView] = useState('list');
  const [filter, setFilter] = useState({});
  const params = new URLSearchParams({view: 'discover', ...Object.fromEntries(Object.entries(filter).filter(([,value]) => value))});
  const data = useResource(api, '/donations?' + params);
  const organizations = useResource(api, view === 'map' ? '/organizations' : null);
  return <>
    <Heading title="Discover donations" text="Find available food within your NGO’s service radius."/>
    {user.verification !== 'APPROVED' && <div className="notice">Your NGO must be verified before you can discover and accept donations.</div>}
    <form className="panel filters" onSubmit={event => {event.preventDefault(); setFilter(Object.fromEntries(new FormData(event.currentTarget)));}}>
      <label>Category<select name="category"><option value="">All categories</option>{categories.map(item => <option key={item}>{item}</option>)}</select></label>
      <label>Urgency<select name="priority"><option value="">Any urgency</option>{['Critical','High priority','Normal priority'].map(item => <option key={item}>{item}</option>)}</select></label>
      <label>Distance (km)<input name="max_distance" type="number" min=".1" max="500" step="any" placeholder="Any"/></label>
      <label>Min. servings<input name="min_servings" type="number" min="1" max="10000" placeholder="Any"/></label>
      <button className="button primary">Apply filters</button>
    </form>
    <div className="tabs" aria-label="Discovery view"><button aria-pressed={view === 'list'} onClick={() => setView('list')}><List size={18}/> List</button><button aria-pressed={view === 'map'} onClick={() => setView('map')}><MapIcon size={18}/> Map</button></div>
    <Load resource={data}>{rows => view === 'list' ? <DonationCards rows={rows} discover/> :
      <Load resource={organizations}>{ngos => <Suspense fallback={<p>Loading map…</p>}><AreaMap donations={rows} ngos={ngos}/><div className="section-row"><h2>Map listings</h2></div><DonationCards rows={rows} discover/></Suspense>}</Load>
    }</Load>
  </>;
}

const actionLabels = {
  accept: 'Accept donation', pickup: 'Confirm pickup', complete: 'Confirm distribution',
  cancel: 'Cancel donation', reject: 'Reject as unsuitable', report: 'Report concern',
};
const actionDescriptions = {
  accept: 'Accepting reserves this donation for your NGO and reveals the pickup details.',
  pickup: 'Confirm that your organization collected the listed food.',
  complete: 'Confirm that your organization successfully distributed the food.',
  cancel: 'This removes the donation from discovery and alerts the assigned NGO, if any.',
};

function Photo({api, id}) {
  const [src, setSrc] = useState('');
  const [failed, setFailed] = useState(false);
  useEffect(() => {
    let url;
    let alive = true;
    api(`/donations/${id}/photo`, {blob: true}).then(blob => {
      if (alive) {
        url = URL.createObjectURL(blob);
        setSrc(url);
      }
    }).catch(() => { if (alive) setFailed(true); });
    return () => {alive = false; if (url) URL.revokeObjectURL(url);};
  }, [api, id]);
  return failed ? <p className="muted">Photo unavailable.</p> : src ? <img className="donation-photo" src={src} alt="Food photo supplied by donor"/> : null;
}

function MatchList({api, id}) {
  const matches = useResource(api, `/donations/${id}/matches`);
  return <section className="panel detail-panel"><h2>Recommended NGOs</h2>
    <Load resource={matches}>{rows => rows.length ? <div className="record-list">{rows.map(item => <div className="record" key={item.id}><div><strong>{item.name}</strong><p>{item.reason}</p></div><span className="status status-approved">{item.score}% match</span></div>)}</div> : <p className="muted">No verified NGOs currently match this listing’s collection requirements.</p>}</Load>
  </section>;
}

function DonationDetail({api, user, notify, id, item, refresh}) {
  const [action, setAction] = useState('');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const donor = user.role === 'donor', ngo = user.role === 'ngo';
  const openAction = next => {setError(''); setAction(next);};
  const buttons = [];
  if (ngo && item.status === 'AVAILABLE' && item.eligible) buttons.push('accept');
  if (ngo && item.address && item.status === 'ACCEPTED') buttons.push('pickup', 'reject');
  if (ngo && item.address && item.status === 'PICKED_UP') buttons.push('complete', 'reject');
  if (donor && ['AVAILABLE','ACCEPTED'].includes(item.status)) buttons.push('cancel');
  if (donor || ngo) buttons.push('report');

  async function submit(event) {
    event.preventDefault();
    setBusy(true);
    setError('');
    const reason = new FormData(event.currentTarget).get('reason') || '';
    try {
      await api(`/donations/${id}/${action === 'report' ? 'reports' : 'transition'}`, {method: 'POST', body: {action, reason}});
      notify(action === 'report' ? 'Concern sent to the administrator.' : 'Donation status updated.');
      setAction('');
      refresh();
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }
  return <>
    <Heading title={item.name} text={item.donor + ' · ' + item.locality}><Status value={item.status}/></Heading>
    <div className="detail-grid">
      <section className="panel detail-panel">
        {item.has_photo && <Photo api={api} id={id}/>}
        <h2>Donation details</h2><p>{item.description}</p>
        <dl className="details">
          <dt>Food category</dt><dd>{item.category} · {item.vegetarian ? 'Vegetarian' : 'Non-vegetarian'}</dd>
          <dt>Quantity</dt><dd>{item.weight} kg · {item.servings} estimated servings</dd>
          <dt>Collection deadline</dt><dd>{dateTime(item.deadline)} {['AVAILABLE','ACCEPTED'].includes(item.status) && <Countdown deadline={item.deadline}/>}</dd>
          {item.ngo && <><dt>Assigned NGO</dt><dd>{item.ngo}</dd></>}
          <dt>Pickup</dt><dd>{item.address ? <span className="inline-icon"><MapPin size={16}/>{item.address}</span> : item.locality + ' (approximate)'}</dd>
        </dl>
        {buttons.length > 0 && <div className="action-row">{buttons.map(key => <button className={'button ' + (['accept','pickup','complete'].includes(key) ? 'primary' : 'outline')} key={key} onClick={() => openAction(key)}>{actionLabels[key]}</button>)}</div>}
      </section>
      <section className="panel detail-panel"><h2>Food handling declaration</h2>
        <dl className="details"><dt>Prepared</dt><dd>{dateTime(item.safety.prepared_at)}</dd><dt>Storage</dt><dd>{item.safety.storage}</dd><dt>Known allergens</dt><dd>{item.safety.allergens}</dd><dt>Packaging</dt><dd>Declared securely packaged</dd></dl>
        <p className="muted">The donor provided these details. Use your organization’s intake procedures to assess the food at pickup.</p>
      </section>
    </div>
    {donor && item.status === 'AVAILABLE' && <MatchList api={api} id={id}/>}
    {item.history?.length > 0 && <section className="panel detail-panel"><h2>Activity timeline</h2><ol className="timeline">{item.history.map((entry,index) => <li key={index}><span className="timeline-dot"/><div><strong>{label(entry.action)}</strong>{entry.detail && <p>{entry.detail}</p>}<small>{dateTime(entry.created_at)}</small></div></li>)}</ol></section>}
    {action && <Modal title={actionLabels[action]} onClose={() => {if (!busy) setAction('');}}>
      <form className="form-stack" onSubmit={submit}>
        {actionDescriptions[action] && <p>{actionDescriptions[action]}</p>}
        {['report','reject'].includes(action) && <label>Describe the concern<textarea name="reason" required minLength="5" maxLength="500" rows="4"/></label>}
        {error && <div className="notice error" role="alert">{error}</div>}
        <div className="action-row"><button type="button" className="button outline" disabled={busy} onClick={() => setAction('')}>Go back</button><button className="button primary" disabled={busy}>{busy ? 'Saving…' : 'Confirm'}</button></div>
      </form>
    </Modal>}
  </>;
}

export function Detail({api, user, notify}) {
  const {id} = useParams();
  const data = useResource(api, '/donations/' + id);
  return <Load resource={data}>{item => <DonationDetail api={api} user={user} notify={notify} id={id} item={item} refresh={data.refresh}/>}</Load>;
}

export function Impact({api, user}) {
  const resource = useResource(api, '/impact');
  return <>
    <Heading title="Impact analytics" text="Track food redistributed through completed donations."/>
    <Load resource={resource}>{data => <>
      <Metrics data={data} admin={user.role === 'admin'} extended/>
      <section className="panel detail-panel"><h2>Servings redistributed</h2><p className="muted">Estimated servings by completion date, last seven days (UTC).</p>
        <Suspense fallback={<p>Loading chart…</p>}><ImpactChart data={data.trend}/></Suspense>
      </section>
      <div className="notice">CO₂e illustration uses {data.example_co2e_factor} kg CO₂e per kg of recorded food. This example factor shows how the calculation works. An actual footprint estimate would require a validated factor.</div>
    </>}</Load>
  </>;
}

export function Inbox({api, notify, refreshCount}) {
  const data = useResource(api, '/notifications');
  const [error, setError] = useState('');
  async function markRead() {
    setError('');
    try {
      await api('/notifications/read', {method:'POST'});
      notify('Messages marked as read.');
      data.refresh();
      refreshCount();
    } catch (err) {
      setError(err.message);
    }
  }
  return <>
    <Heading title="Notifications" text="Updates on donations, collections and deadlines."><button className="button outline" onClick={markRead}><CheckCircle2 size={18}/> Mark all read</button></Heading>
    {error && <div className="notice error" role="alert">{error}</div>}
    <Load resource={data}>{rows => rows.length ? <div className="panel record-list">{rows.map(item => <div className="record" key={item.id}><span className="step-icon"><Bell size={18}/></span><div className="grow"><strong>{item.message}</strong><p>{item.kind === 'REMINDER' ? 'Active reminder' : dateTime(item.created_at)}{!item.read ? ' · New' : ''}</p></div><Link className="text-link" to={`/app/donations/${item.donation_id}`}>View <ArrowRight size={16}/></Link></div>)}</div> : <Empty title="You’re all caught up" Icon={Bell}/>}</Load>
  </>;
}

export function Users({api, notify}) {
  const [params, setParams] = useSearchParams();
  const verify = params.get('tab') === 'verification';
  const resource = useResource(api, '/admin/users');
  const [pending, setPending] = useState(null);
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);
  function ask(user, status) {
    setError('');
    setPending({user, status, title: status ? `Set verification to ${label(status).toLowerCase()}` : user.active ? 'Suspend account' : 'Restore account'});
  }
  async function change() {
    setBusy(true);
    setError('');
    try {
      const {user, status} = pending;
      await api('/admin/' + (status ? 'ngos/' : 'users/') + user.id, {method: 'PATCH', body: status ? {status} : {active: !user.active}});
      setPending(null);
      resource.refresh();
      notify('Account updated.');
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }
  return <>
    <Heading title={verify ? 'NGO verification' : 'User management'} text={verify ? 'Review and approve organizations before they can accept donations.' : 'Review donor and NGO accounts and manage their access.'}/>
    <div className="tabs"><button aria-pressed={!verify} onClick={() => setParams({})}>All accounts</button><button aria-pressed={verify} onClick={() => setParams({tab:'verification'})}>NGO verification</button></div>
    <Load resource={resource}>{rows => {
      const relevant = rows.filter(item => !verify || item.role === 'ngo');
      return relevant.length ? <div className="panel record-list">{relevant.map(item => <div className="record" key={item.id}>
        <div className="grow"><strong>{item.name}</strong><p>{item.email} · {item.role === 'ngo' ? 'NGO' : label(item.role)}{verify ? ` · ${item.locality || 'No locality'} · ${item.capacity} servings · ${item.radius} km` : ''}</p></div>
        <Status value={verify ? item.verification : item.active ? 'ACTIVE' : 'SUSPENDED'}/>
        <div className="action-row">{verify ? <>
          {item.verification !== 'APPROVED' && <button className="button primary compact" onClick={() => ask(item,'APPROVED')}>Approve</button>}
          {item.verification !== 'REJECTED' && <button className="button outline compact" onClick={() => ask(item,'REJECTED')}>Reject</button>}
        </> : item.role !== 'admin' && <button className="button outline compact" onClick={() => ask(item)}>{item.active ? 'Suspend' : 'Restore'}</button>}</div>
      </div>)}</div> : <Empty title="No accounts to display"/>;
    }}</Load>
    {pending && <Modal title={pending.title} onClose={() => {if (!busy) setPending(null);}}>
      <p>{pending.user.name}</p>
      {error && <div role="alert" className="notice error">{error}</div>}
      <div className="action-row"><button className="button outline" disabled={busy} onClick={() => setPending(null)}>Go back</button><button className="button primary" disabled={busy} onClick={change}>{busy ? 'Saving…' : 'Confirm'}</button></div>
    </Modal>}
  </>;
}

export function Reports({api, notify}) {
  const [tab, setTab] = useState('reports');
  const [item, setItem] = useState(null);
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);
  const data = useResource(api, '/admin/' + tab);
  async function resolve(event) {
    event.preventDefault();
    setBusy(true);
    setError('');
    try {
      await api('/admin/reports/' + item.id, {method:'PATCH',body:{resolution:new FormData(event.currentTarget).get('resolution')}});
      setItem(null);
      data.refresh();
      notify('Report resolved.');
    } catch(err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }
  return <>
    <Heading title="Reports and activity" text="Review food handling complaints and the platform activity log."/>
    <div className="tabs"><button aria-pressed={tab === 'reports'} onClick={() => setTab('reports')}>Reports</button><button aria-pressed={tab === 'activity'} onClick={() => setTab('activity')}>Activity log</button></div>
    <Load resource={data}>{rows => rows.length ? <div className="panel record-list">{rows.map(entry => <div className="record" key={entry.id}>
      <div className="grow"><strong>{entry.donation || label(entry.action || '')}</strong><p>{entry.reason || entry.detail}</p><p>{dateTime(entry.created_at)}{entry.resolution && ' · ' + entry.resolution}</p></div>
      {entry.donation_id && <Link className="text-link" to={`/app/donations/${entry.donation_id}`}>Donation <ArrowRight size={16}/></Link>}
      {tab === 'reports' && (entry.resolved_at ? <Status value="RESOLVED"/> : <button className="button outline compact" onClick={() => {setError(''); setItem(entry);}}>Resolve</button>)}
    </div>)}</div> : <Empty title={tab === 'reports' ? 'No reports submitted' : 'No activity yet'}/>}</Load>
    {item && <Modal title="Resolve report" onClose={() => {if (!busy) setItem(null);}}><form className="form-stack" onSubmit={resolve}><label>Resolution<textarea name="resolution" minLength="5" maxLength="500" required rows="4"/></label>{error && <div className="notice error" role="alert">{error}</div>}<button className="button primary" disabled={busy}>{busy ? 'Saving…' : 'Confirm resolution'}</button></form></Modal>}
  </>;
}
