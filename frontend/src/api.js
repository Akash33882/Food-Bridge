export const categories = ['Prepared meals', 'Produce', 'Bakery', 'Packaged'];
export const donorTypes = ['Household', 'Restaurant', 'Hotel', 'Hostel', 'Cafeteria', 'Event organizer'];
export const dateTime = epoch => new Date(epoch * 1000).toLocaleString(undefined, {dateStyle: 'medium', timeStyle: 'short'});
export const label = value => value.toLowerCase().replaceAll('_', ' ').replace(/^./, c => c.toUpperCase());

export async function request(path, token, options = {}) {
  const headers = new Headers(options.headers);
  if (token) headers.set('Authorization', 'Bearer ' + token);
  let body = options.body;
  if (body && !(body instanceof FormData) && !(body instanceof URLSearchParams)) {
    headers.set('Content-Type', 'application/json');
    body = JSON.stringify(body);
  }
  const response = await fetch('/api' + path, {...options, body, headers});
  if (!response.ok) {
    const payload = await response.json().catch(() => ({}));
    const detail = Array.isArray(payload.detail)
      ? payload.detail.map(item => (item.loc?.at(-1) || 'Input') + ' — ' + item.msg).join('. ')
      : payload.detail;
    const error = new Error(detail || 'Unable to complete the request. Please try again.');
    error.status = response.status;
    throw error;
  }
  return options.blob ? response.blob() : response.json();
}
