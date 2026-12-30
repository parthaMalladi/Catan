import { useEffect, useState } from 'react'
import { api } from './api'

const page = { maxWidth: 340, margin: '40px auto', padding: 16, textAlign: 'left' }
const stack = { display: 'flex', flexDirection: 'column', gap: 10, marginBottom: 16 }
const field = { display: 'block', width: '100%', boxSizing: 'border-box', padding: 8 }

function Field({ label, ...props }) {
  return (
    <label>
      {label}
      <input style={field} {...props} />
    </label>
  )
}

function AuthForm({ onUser, run }) {
  const [mode, setMode] = useState('login')
  const registering = mode === 'register'

  function submit(e) {
    e.preventDefault()
    const body = Object.fromEntries(new FormData(e.target))
    if (!body.display_name) delete body.display_name // backend uses the username
    run(async () => onUser(await api(mode + '/', { method: 'POST', body })))
  }

  return (
    <>
      <h2>{registering ? 'Create account' : 'Log in'}</h2>
      <form style={stack} onSubmit={submit}>
        <Field label="Username" name="username" autoComplete="username" required />
        {registering && (
          <>
            <Field label="Email" name="email" type="email" />
            <Field label="Display name (optional)" name="display_name" />
          </>
        )}
        <Field label="Password" name="password" type="password" required />
        <button>{registering ? 'Create account' : 'Log in'}</button>
      </form>
      <button type="button" onClick={() => setMode(registering ? 'login' : 'register')}>
        {registering ? 'I already have an account' : 'I need an account'}
      </button>
    </>
  )
}

function Profile({ user, onUser, run }) {
  function save(e) {
    e.preventDefault()
    const body = Object.fromEntries(new FormData(e.target))
    run(async () => onUser(await api('me/', { method: 'PATCH', body })), 'Profile saved')
  }

  function logOut() {
    run(async () => {
      await api('logout/', { method: 'POST' })
      onUser(null)
    }, 'Logged out')
  }

  return (
    <>
      <h2>Signed in as {user.username}</h2>
      <p>Games played: {user.games_played ?? 0}. Games won: {user.games_won ?? 0}.</p>
      <form style={stack} onSubmit={save}>
        <Field label="Display name" name="display_name" defaultValue={user.display_name ?? ''} required />
        <Field label="Email" name="email" type="email" defaultValue={user.email} />
        <button>Save changes</button>
      </form>
      <button type="button" onClick={logOut}>Log out</button>
    </>
  )
}

export default function App() {
  const [user, setUser] = useState(null)
  const [loading, setLoading] = useState(true)
  const [message, setMessage] = useState('')

  // On page load, ask Django whether we already have a session.
  useEffect(() => {
    api('me/')
      .then(setUser)
      .catch((err) => {
        if (err.status !== 403) setMessage(err.message) // 403 just means logged out
      })
      .finally(() => setLoading(false))
  }, [])

  async function run(action, success = '') {
    setMessage('')
    try {
      await action()
      setMessage(success)
    } catch (err) {
      setMessage(err.message)
    }
  }

  if (loading) return <p style={page}>Loading…</p>

  return (
    <main style={page}>
      {user ? (
        <Profile user={user} onUser={setUser} run={run} />
      ) : (
        <AuthForm onUser={setUser} run={run} />
      )}
      {message && <p role="status" style={{ whiteSpace: 'pre-line' }}>{message}</p>}
    </main>
  )
}