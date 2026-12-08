import React, {useCallback, useEffect, useState} from 'react';
import {createRoot} from 'react-dom/client';
import {BrowserRouter, Link, Navigate, NavLink, Route, Routes, useLocation, useNavigate} from 'react-router-dom';
import {BarChart3, Bell, CircleCheck, ClipboardList, Compass, House, LogOut, Menu, PlusCircle, Settings, ShieldCheck, Users, X} from 'lucide-react';
import '@fontsource-variable/dm-sans';
import '@fontsource/instrument-serif/400.css';
import '@fontsource/instrument-serif/400-italic.css';
import {request} from './api';
import {Brand, Entry, Landing} from './public';
import {CreateDonation, Profile} from './forms';
import {Dashboard, Detail, Discover, History, Impact, Inbox, Reports, Users as UserManagement} from './pages';
import './style.css';

const menu = {
  donor: [['', 'Overview', House], ['new', 'Create donation', PlusCircle], ['listings', 'My donations', ClipboardList]],
  ngo: [['', 'Overview', House], ['discover', 'Discover donations', Compass], ['listings', 'My collections', ClipboardList]],
  admin: [['', 'Overview', House], ['users', 'User management', Users], ['monitor', 'Donation monitoring', ClipboardList], ['reports', 'Reports and activity', ShieldCheck]],
};

function Workspace({user, setUser, api, signOut}) {
  const [navOpen, setNavOpen] = useState(false);
  const [toast, setToast] = useState('');
  const [count, setCount] = useState(0);
  const location = useLocation();
  const navigate = useNavigate();
  const refreshCount = useCallback(() => {
    api('/notifications').then(rows => setCount(rows.filter(item => !item.read).length)).catch(() => {});
  }, [api]);
  useEffect(() => {
    refreshCount();
    const timer = setInterval(refreshCount, 20000);
    return () => clearInterval(timer);
  }, [refreshCount, location.pathname]);
  useEffect(() => {
    if (!toast) return;
    const timer = setTimeout(() => setToast(''), 4000);
    return () => clearTimeout(timer);
  }, [toast]);
  const notify = message => {setToast(message); refreshCount();};
  const props = {api, user, setUser, notify};
  const sections = [...menu[user.role], ['impact', 'Impact analytics', BarChart3], ['profile', 'Profile', Settings]];

  return <div className="workspace">
    <aside className={navOpen ? 'sidebar sidebar-open' : 'sidebar'}>
      <div className="sidebar-top"><Brand to="/app"/><button className="icon-btn mobile-menu" aria-label="Close menu" onClick={() => setNavOpen(false)}><X size={20}/></button></div>
      <div className="sidebar-role">{({donor:'DONOR WORKSPACE',ngo:'NGO WORKSPACE',admin:'ADMIN WORKSPACE'})[user.role]}</div>
      <nav aria-label="Workspace navigation">{sections.map(([path,title,Icon]) => <NavLink key={path} end={!path} onClick={() => setNavOpen(false)} to={'/app' + (path ? '/' + path : '')}><Icon size={19}/>{title}</NavLink>)}</nav>
      <button className="signout" onClick={() => {signOut(); navigate('/login');}}><LogOut size={18}/> Sign out</button>
    </aside>
    <div className="workspace-body">
      <header className="workspace-top">
        <button className="icon-btn mobile-menu" aria-label="Open menu" aria-expanded={navOpen} onClick={() => setNavOpen(!navOpen)}><Menu size={23}/></button>
        {user.demo && <span className="demo-indicator">Demo data</span>}
        <div className="workspace-top-actions">
          <NavLink to="/app/notifications" className="icon-btn notification-btn" aria-label={`Notifications, ${count} unread`}><Bell size={20}/>{count > 0 && <span>{count}</span>}</NavLink>
          <Link className="avatar" aria-label="Your profile" to="/app/profile">{user.name.trim().split(/\s+/).slice(0,2).map(word => word[0]).join('').toUpperCase()}</Link>
        </div>
      </header>
      <main className="app-content">
        <Routes>
          <Route index element={<Dashboard {...props}/>}/>
          {user.role === 'donor' && <Route path="new" element={<CreateDonation {...props}/>}/>}
          {user.role === 'ngo' && <Route path="discover" element={<Discover {...props}/>}/>}
          {user.role !== 'admin' && <Route path="listings" element={<History {...props}/>}/>}
          {user.role === 'admin' && <>
            <Route path="users" element={<UserManagement {...props}/>}/>
            <Route path="monitor" element={<History {...props} monitor/>}/>
            <Route path="reports" element={<Reports {...props}/>}/>
          </>}
          <Route path="donations/:id" element={<Detail {...props}/>}/>
          <Route path="impact" element={<Impact {...props}/>}/>
          <Route path="profile" element={<Profile {...props}/>}/>
          <Route path="notifications" element={<Inbox {...props} refreshCount={refreshCount}/>}/>
          <Route path="*" element={<Navigate to="/app" replace/>}/>
        </Routes>
      </main>
    </div>
    {toast && <div className="toast" role="status"><CircleCheck size={20}/>{toast}</div>}
  </div>;
}

function App() {
  const [token, setToken] = useState(() => sessionStorage.getItem('foodbridge-token') || '');
  const [user, setUser] = useState(null);
  const [error, setError] = useState('');
  const location = useLocation();
  const privatePage = location.pathname === '/app' || location.pathname.startsWith('/app/');
  const signOut = useCallback(() => {
    sessionStorage.removeItem('foodbridge-token');
    setToken('');
    setUser(null);
  }, []);
  const api = useCallback(async (path, options) => {
    try {
      return await request(path, token, options);
    } catch (err) {
      if (err.status === 401) signOut();
      throw err;
    }
  }, [token, signOut]);

  useEffect(() => {
    let active = true;
    if (token && privatePage) api('/me').then(result => {
      if (active) {setUser(result); setError('');}
    }).catch(err => {
      if (active && err.status !== 401) setError(err.message);
    });
    return () => {active = false;};
  }, [token, api, privatePage, location.pathname]);

  useEffect(() => {window.scrollTo(0, 0);}, [location.pathname]);

  function session(result) {
    sessionStorage.setItem('foodbridge-token', result.access_token);
    setToken(result.access_token);
    setUser(result.user);
  }

  return <Routes>
    <Route index element={<Landing/>}/>
    <Route path="/login" element={<Entry key="login" onSession={session}/>}/>
    <Route path="/register" element={<Entry key={'register'+location.search} register onSession={session}/>}/>
    <Route path="/app/*" element={
      !token ? <Navigate to="/login" replace/> :
      user ? <Workspace user={user} setUser={setUser} api={api} signOut={signOut}/> :
      <div className="session-state" role="status">{error ? <><p>{error}</p><button className="button primary" onClick={() => window.location.reload()}>Try again</button></> : 'Loading your workspace…'}</div>
    }/>
    <Route path="*" element={<Navigate to="/" replace/>}/>
  </Routes>;
}

createRoot(document.getElementById('root')).render(<BrowserRouter><App/></BrowserRouter>);
