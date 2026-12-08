import {useEffect, useRef} from 'react';
import L from 'leaflet';
import 'leaflet/dist/leaflet.css';

export default function AreaMap({donations = [], ngos = []}) {
  const ref = useRef(null);
  useEffect(() => {
    const map = L.map(ref.current, {scrollWheelZoom: false}).setView([12.3052, 76.6551], 12);
    const tiles = L.tileLayer('https://tile.openstreetmap.org/{z}/{x}/{y}.png', {
      attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap contributors</a>',
      maxZoom: 19,
    }).addTo(map);
    const unavailable = L.control({position: 'bottomleft'});
    unavailable.onAdd = () => {
      const banner = L.DomUtil.create('div', 'map-tile-note');
      banner.textContent = 'Basemap unavailable. Donation and NGO markers are still shown.';
      return banner;
    };
    let tileLoaded = false;
    let noteVisible = false;
    tiles.on('tileload', () => {
      tileLoaded = true;
      if (noteVisible) {
        unavailable.remove();
        noteVisible = false;
      }
    });
    tiles.on('tileerror', () => {
      if (!tileLoaded && !noteVisible) {
        unavailable.addTo(map);
        noteVisible = true;
      }
    });
    const points = [];
    function marker(lat, lon, name, description, color, listingId) {
      points.push([lat, lon]);
      const popup = document.createElement('div');
      const title = document.createElement('strong');
      title.textContent = name;
      const detail = document.createElement('div');
      detail.textContent = description;
      popup.append(title, detail);
      if (listingId) {
        const link = document.createElement('a');
        link.href = '/app/donations/' + listingId;
        link.textContent = 'View donation';
        popup.append(link);
      }
      L.circleMarker([lat, lon], {color: '#fff', weight: 2, radius: 9, fillColor: color, fillOpacity: 1}).addTo(map).bindPopup(popup);
    }
    ngos.forEach(item => marker(item.lat, item.lon, item.name, item.locality || 'Verified NGO', '#247255'));
    donations.forEach(item => marker(item.approx_lat, item.approx_lon, item.name, `${item.urgency} · ${item.locality} · ${item.distance_km} km`, '#c45f35', item.id));
    if (points.length) map.fitBounds(points, {padding: [36, 36], maxZoom: 13});
    return () => map.remove();
  }, [donations, ngos]);
  return <div className="map-wrap"><div ref={ref} className="map" aria-label="Map of approximate food donation and NGO locations"/><div className="map-legend"><span><i/> Verified NGO</span><span><i/> Donation area</span><span>Locations are approximate</span></div></div>;
}
