import {useState} from 'react';
import {useNavigate} from 'react-router-dom';
import {Camera, LocateFixed, ShieldCheck} from 'lucide-react';
import {categories, donorTypes} from './api';
import {Heading, Status} from './components';

function localInput(epoch) {
  const date = new Date(epoch);
  date.setMinutes(date.getMinutes() - date.getTimezoneOffset());
  return date.toISOString().slice(0, 16);
}

function Coordinates({value, onChange}) {
  const [message, setMessage] = useState('');
  function locate() {
    if (!navigator.geolocation) {
      setMessage('Location is unavailable. Enter coordinates manually.');
      return;
    }
    setMessage('Requesting location…');
    navigator.geolocation.getCurrentPosition(({coords}) => {
      onChange({lat: coords.latitude.toFixed(6), lon: coords.longitude.toFixed(6)});
      setMessage('Coordinates updated.');
    }, () => setMessage('Location access was unavailable. Enter coordinates manually.'), {timeout: 10000});
  }
  return <>
    <div className="fields two">
      <label>Latitude<input required name="lat" type="number" min="-90" max="90" step="any" placeholder="12.3052" value={value.lat} onChange={e => onChange({...value, lat: e.target.value})}/></label>
      <label>Longitude<input required name="lon" type="number" min="-180" max="180" step="any" placeholder="76.6551" value={value.lon} onChange={e => onChange({...value, lon: e.target.value})}/></label>
    </div>
    <div className="coordinate-actions"><button type="button" className="button outline" onClick={locate}><LocateFixed size={17}/> Use my location</button>{message && <span role="status">{message}</span>}</div>
  </>;
}

export function CreateDonation({api, user, notify}) {
  const navigate = useNavigate();
  const [coords, setCoords] = useState({lat: '', lon: ''});
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [image, setImage] = useState('');
  async function submit(event) {
    event.preventDefault();
    const fields = new FormData(event.currentTarget);
    const data = Object.fromEntries(fields);
    const listing = {
      ...data, vegetarian: data.vegetarian === 'yes', packaged: fields.has('packaged'), declared: fields.has('declared'),
      prepared_at: Math.floor(new Date(data.prepared_at).getTime()/1000), deadline: Math.floor(new Date(data.deadline).getTime()/1000),
    };
    delete listing.image;
    for (const key of ['weight', 'servings', 'lat', 'lon']) listing[key] = Number(data[key]);
    const payload = new FormData();
    payload.set('listing', JSON.stringify(listing));
    if (data.image.size) payload.set('image', data.image);
    setError('');
    setBusy(true);
    try {
      const item = await api('/donations', {method: 'POST', body: payload});
      notify('Donation published.');
      navigate('/app/donations/' + item.id);
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }
  return <>
    <Heading title="Create a donation" text="Share what’s available and when a verified NGO can collect it."/>
    <form className="editor" onSubmit={submit}>
      <section className="panel form-section">
        <h2>Food details</h2>
        <div className="fields two">
          <label>Food name<input name="name" required minLength="2" maxLength="100" placeholder="e.g. Vegetable pulao"/></label>
          <label>Category<select name="category">{categories.map(category => <option key={category}>{category}</option>)}</select></label>
          <label>Dietary type<select name="vegetarian"><option value="yes">Vegetarian</option><option value="no">Non-vegetarian</option></select></label>
          <label>Estimated servings<input name="servings" type="number" min="1" max="10000" required placeholder="e.g. 25"/></label>
          <label>Food weight (kg)<input name="weight" type="number" min="0.01" max="10000" step="any" required placeholder="e.g. 8.5"/></label>
          <label>Food photo (optional)<span className="photo-field"><Camera size={17}/><span>{image || 'Choose a photo (up to 5 MB)'}</span><input aria-label="Food photo" type="file" name="image" accept="image/jpeg,image/png,image/webp" onChange={e => setImage(e.target.files[0]?.name || '')}/></span></label>
        </div>
        <label>Description<textarea name="description" required minLength="2" maxLength="1000" rows="3" placeholder="Describe the food and portions."/></label>
      </section>
      <section className="panel form-section">
        <h2>Pickup details</h2>
        <div className="fields two">
          <label>Locality<input name="locality" minLength="2" maxLength="100" defaultValue={user.locality} required placeholder="e.g. Gokulam"/></label>
          <label>Collection deadline<input name="deadline" type="datetime-local" required defaultValue={localInput(Date.now()+3*3600000)}/></label>
        </div>
        <label>Exact pickup address<input name="address" required minLength="2" maxLength="240" placeholder="Building, street and pickup instructions"/></label>
        <p className="muted">Your exact address is shared with the NGO that accepts this donation.</p>
        <Coordinates value={coords} onChange={setCoords}/>
        {user.demo && <button className="text-link" type="button" onClick={() => setCoords({lat:'12.330',lon:'76.632'})}>Use sample Mysuru coordinates</button>}
      </section>
      <section className="panel form-section">
        <h2 className="inline-icon"><ShieldCheck size={22}/> Food handling declaration</h2>
        <div className="fields two">
          <label>Preparation time<input name="prepared_at" type="datetime-local" required defaultValue={localInput(Date.now()-1800000)}/></label>
          <label>Storage conditions<input name="storage" required minLength="2" maxLength="120" placeholder="Describe how the food was stored"/></label>
        </div>
        <label>Known allergens<input name="allergens" required minLength="2" maxLength="240" placeholder="List known allergens or write ‘None declared’"/></label>
        <label className="check"><input type="checkbox" name="packaged" required/> The food is packaged securely for collection.</label>
        <label className="check"><input type="checkbox" name="declared" required/> I confirm these food handling details are accurate.</label>
      </section>
      {error && <div className="notice error" role="alert">{error}</div>}
      <button className="button primary" disabled={busy}>{busy ? 'Publishing…' : 'Publish donation'}</button>
    </form>
  </>;
}

export function Profile({api, user, setUser, notify}) {
  const [coords, setCoords] = useState({lat: user.lat ?? '', lon: user.lon ?? ''});
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  async function submit(event) {
    event.preventDefault();
    const fields = new FormData(event.currentTarget);
    const data = Object.fromEntries(fields);
    if (user.role === 'ngo') {
      data.categories = fields.getAll('categories');
      data.available = fields.has('available');
      for (const key of ['capacity', 'radius', 'lat', 'lon']) data[key] = Number(data[key]);
    }
    setBusy(true);
    setError('');
    try {
      setUser(await api('/me/' + user.role, {method: 'PUT', body: data}));
      notify('Profile saved.');
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }
  return <>
    <Heading title="Your profile" text="Manage your organization and collection preferences."/>
    <form className="panel form-section editor" onSubmit={submit}>
      {user.role === 'ngo' && <div className="inline-icon">Verification <Status value={user.verification}/></div>}
      <div className="fields two">
        <label>{user.role === 'ngo' ? 'Organization name' : 'Name'}<input name="name" required minLength="2" maxLength="100" defaultValue={user.name}/></label>
        <label>Email<input value={user.email} readOnly/></label>
        {user.role !== 'admin' && <label>Locality<input name="locality" required minLength="2" maxLength="100" defaultValue={user.locality}/></label>}
        {user.role === 'donor' && <label>Donor type<select name="donor_type" defaultValue={user.donor_type}>{donorTypes.map(type => <option key={type}>{type}</option>)}</select></label>}
      </div>
      {user.role === 'ngo' && <>
        <div className="fields two">
          <label>Collection capacity (servings)<input required type="number" name="capacity" min="1" max="10000" defaultValue={user.capacity}/></label>
          <label>Service radius (km)<input required type="number" name="radius" min=".1" max="500" step="any" defaultValue={user.radius}/></label>
        </div>
        <Coordinates value={coords} onChange={setCoords}/>
        <fieldset><legend>Accepted categories</legend><div className="checks">{categories.map(category => <label className="check" key={category}><input type="checkbox" name="categories" value={category} defaultChecked={user.categories.split(',').includes(category)}/>{category}</label>)}</div></fieldset>
        <label className="check"><input type="checkbox" name="available" defaultChecked={user.available}/> Available to collect donations</label>
      </>}
      {error && <div role="alert" className="notice error">{error}</div>}
      {user.role !== 'admin' && <button className="button primary" disabled={busy}>{busy ? 'Saving…' : 'Save profile'}</button>}
    </form>
  </>;
}
