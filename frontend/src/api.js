// Small wrapper around fetch for the Django session + CSRF setup.
// Finds one cookie by name. Returns '' if it isn't there.
function getCookie(name) {
  const match = document.cookie.match(new RegExp('(?:^|; )' + name + '=([^;]*)'))
  return match ? decodeURIComponent(match[1]) : ''
}

// The one place that talks to Django. 'path' is what follows /api/, e.g. 'users/me/'.
// 'export' lets other files import it.
// 'async' means it can 'await' slow things like the network. This is plain JavaScript, not React.
export async function api(path, { method = 'GET', body } = {}) {
  // Build the extra information sent along with the request.
  const headers = {}
  if (body) headers['Content-Type'] = 'application/json'
  // Django sets the csrftoken cookie at login; send it back on writes.
  if (method !== 'GET') headers['X-CSRFToken'] = getCookie('csrftoken')

  // Send the request and wait for the reply.
  const res = await fetch('/api/' + path, {
    method,
    headers,
    body: body ? JSON.stringify(body) : undefined,
  })
  // Read the reply as text, then try to turn it into an object.
  const text = await res.text()
  let data = null
  try {
    data = text ? JSON.parse(text) : null
  } catch {
    data = { detail: `Server error (${res.status}). Check the Django terminal.` }
  }
  // fetch does not throw on 400 or 500, so check for failure yourself.
  if (!res.ok) {
    const message = data
      ? Object.entries(data)
          .map(([field, msg]) => {
            const value = [msg].flat().join(' ')
            return field === 'detail' || field === 'non_field_errors' ? value : `${field}: ${value}`
          })
          .join('\n')
      : `Request failed (${res.status}). Is Django running?`
    // Throw, so the caller's 'catch' runs. The status is attached for later checks.
    const error = new Error(message)
    error.status = res.status
    throw error
  }
  // Success: hand the data back.
  return data
}