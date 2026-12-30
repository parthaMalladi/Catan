// Small wrapper around fetch for the Django session + CSRF setup.
function getCookie(name) {
  const match = document.cookie.match(new RegExp('(?:^|; )' + name + '=([^;]*)'))
  return match ? decodeURIComponent(match[1]) : ''
}

export async function api(path, { method = 'GET', body } = {}) {
  const headers = {}
  if (body) headers['Content-Type'] = 'application/json'
  // Django sets the csrftoken cookie at login; send it back on writes.
  if (method !== 'GET') headers['X-CSRFToken'] = getCookie('csrftoken')

  const res = await fetch('/api/users/' + path, {
    method,
    headers,
    body: body ? JSON.stringify(body) : undefined,
  })
  const text = await res.text()
  let data = null
  try {
    data = text ? JSON.parse(text) : null
  } catch {
    data = { detail: `Server error (${res.status}). Check the Django terminal.` }
  }
  if (!res.ok) {
    const message = data
      ? Object.entries(data)
          .map(([field, msg]) => {
            const value = [msg].flat().join(' ')
            return field === 'detail' || field === 'non_field_errors' ? value : `${field}: ${value}`
          })
          .join('\n')
      : `Request failed (${res.status}). Is Django running?`
    const error = new Error(message)
    error.status = res.status
    throw error
  }
  return data
}