import {useEffect, useState} from 'react';
import {Link, NavLink, useLocation, useNavigate} from 'react-router-dom';
import {ArrowDown, ArrowLeft, ArrowRight, Building2, HandHeart, Leaf, Menu, PackageCheck, ShieldCheck, Sprout, Utensils, X} from 'lucide-react';
import {request} from './api';
import hero from './community.webp';

export function Brand({to = '/'}) {
  return <Link to={to} className="brand"><span className="brand-mark"><Sprout size={23} strokeWidth={2.2}/></span><span>Food<span className="brand-bridge">Bridge</span></span></Link>;
}

export function Landing() {
  const [open, setOpen] = useState(false);
  return <>
    <header className="public-header">
      <div className="public-container public-nav">
        <Brand />
        <button className="icon-btn mobile-menu" aria-label={open ? 'Close navigation' : 'Open navigation'} aria-expanded={open} onClick={() => setOpen(!open)}>{open ? <X/> : <Menu/>}</button>
        <nav className={open ? 'public-links open' : 'public-links'} aria-label="Main navigation">
          <a onClick={() => setOpen(false)} href="#how-it-works">How it works</a>
          <a onClick={() => setOpen(false)} href="#about">About us</a>
          <Link to="/login">Sign in</Link>
          <Link to="/register" className="button primary nav-cta">Get started <ArrowRight size={17}/></Link>
        </nav>
      </div>
    </header>
    <main>
      <section className="public-container hero">
        <div className="hero-copy">
          <p className="kicker"><Leaf size={16}/> A food-sharing network for Mysuru</p>
          <h1>Good food deserves<br className="hero-break"/> a <em>second chance.</em></h1>
          <p className="hero-description">Help surplus food reach people who can use it. Food Bridge connects local donors with verified NGOs to arrange timely pickups and track every donation.</p>
          <div className="hero-actions">
            <Link className="button primary" to="/register?role=donor">Donate food <ArrowRight size={19}/></Link>
            <Link className="button outline" to="/register?role=ngo">Join as an NGO</Link>
          </div>
          <a className="hero-jump" href="#how-it-works"><ArrowDown size={17}/> See how it works</a>
        </div>
        <div className="hero-visual">
          <img src={hero} alt="Two volunteers packing fresh vegetables into boxes at a community kitchen" fetchPriority="high" />
          <span className="visual-caption"><span className="visual-icon"><HandHeart size={24}/></span><span><strong>Rescue Food. Reduce Waste.</strong><small>Restore Hope.</small></span></span>
        </div>
      </section>
      <section className="how-section" id="how-it-works">
        <div className="public-container">
          <div className="section-title"><p className="kicker">HOW IT WORKS</p><h2>From surplus to shared</h2></div>
          <div className="steps">
            {[
              [Utensils, 'List surplus food', 'Add portions, pickup timing and handling details so nearby NGOs can decide if they can collect.'],
              [ShieldCheck, 'Connect with an NGO', 'Verified organizations discover nearby donations and accept the ones they can collect.'],
              [PackageCheck, 'Track the handoff', 'Follow pickup and distribution, then see the servings and food weight recorded for completed donations.'],
            ].map(([Icon, title, copy]) => <article className="step" key={title}><span className="step-icon"><Icon size={24}/></span><h3>{title}</h3><p>{copy}</p></article>)}
          </div>
        </div>
      </section>
      <section id="about" className="public-container about">
        <div><p className="kicker">ABOUT FOOD BRIDGE</p><h2>A local network for surplus food</h2></div>
        <div><p>Food Bridge gives restaurants, hotels, households, cafeterias and event organizers a direct way to share surplus food with verified NGOs. Donors share pickup and handling details. NGOs coordinate collection and confirm distribution.</p><Link to="/register" className="text-link">Create an account <ArrowRight size={18}/></Link></div>
      </section>
    </main>
    <footer className="site-footer"><div className="public-container footer-inner"><Brand/><span>Built for food donors and community organizations in Mysuru.</span><Link to="/login">Sign in <ArrowRight size={16}/></Link></div></footer>
  </>;
}

export function Entry({register, onSession}) {
  const location = useLocation();
  const navigate = useNavigate();
  const initialRole = new URLSearchParams(location.search).get('role') === 'ngo' ? 'ngo' : 'donor';
  const [role, setRole] = useState(initialRole);
  const [demoRoles, setDemoRoles] = useState([]);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  useEffect(() => {
    request('/demo').then(result => setDemoRoles(result.roles)).catch(() => {});
  }, []);

  async function signIn(path, body) {
    setBusy(true);
    setError('');
    try {
      const result = await request(path, null, {method: 'POST', body});
      onSession(result);
      navigate('/app', {replace: true});
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  function submit(event) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    const {email, password, name} = Object.fromEntries(form);
    return register
      ? signIn('/register', {email, password, name, role})
      : signIn('/login', new URLSearchParams({username: email, password}));
  }

  return <main className="entry">
    <div className="entry-art" style={{backgroundImage: `linear-gradient(0deg,#14291deb,transparent 82%), url(${hero})`}}>
      <Brand/><div><p className="kicker"><Leaf size={16}/> Food sharing in Mysuru</p><h1>Good food deserves a <em>second chance.</em></h1></div>
    </div>
    <div className="entry-content">
      <Link to="/" className="text-link back"><ArrowLeft size={17}/> Back to home</Link>
      <div className="entry-form">
        <p className="kicker">FOOD BRIDGE</p>
        <h1>{register ? 'Create an account' : 'Welcome back'}</h1>
        <p>{register ? 'Tell us how you’ll use Food Bridge.' : 'Sign in to manage donations and collections.'}</p>
        {register && <div className="role-options">
          <button type="button" className={role === 'donor' ? 'selected' : ''} onClick={() => setRole('donor')}><HandHeart size={21}/> Food donor</button>
          <button type="button" className={role === 'ngo' ? 'selected' : ''} onClick={() => setRole('ngo')}><Building2 size={21}/> NGO</button>
        </div>}
        <form className="form-stack" onSubmit={submit}>
          {register && <label>{role === 'ngo' ? 'Organization name' : 'Your name or business name'}<input name="name" required minLength="2" maxLength="100" autoComplete="name"/></label>}
          <label>Email address<input name="email" type="email" required maxLength="254" autoComplete="email" placeholder="you@example.com"/></label>
          <label>Password<input name="password" type="password" required minLength={register ? 8 : undefined} maxLength="128" autoComplete={register ? 'new-password' : 'current-password'} placeholder={register ? 'At least 8 characters' : 'Enter your password'}/></label>
          {error && <div className="notice error" role="alert">{error}</div>}
          <button className="button primary" disabled={busy}>{busy ? 'Please wait…' : register ? 'Create account' : 'Sign in'} <ArrowRight size={18}/></button>
        </form>
        {!register && demoRoles.length > 0 && <div className="demo-options">
          <p>Explore with sample data</p>
          <div>{demoRoles.map(item => <button key={item} className="button outline" disabled={busy} onClick={() => signIn('/demo/' + item)}>{({donor: 'Donor demo', ngo: 'NGO demo', admin: 'Admin demo'})[item]}</button>)}</div>
        </div>}
        <p className="entry-switch">{register ? 'Already have an account?' : 'New to Food Bridge?'} <NavLink to={register ? '/login' : '/register'}>{register ? 'Sign in' : 'Create an account'}</NavLink></p>
      </div>
    </div>
  </main>;
}
