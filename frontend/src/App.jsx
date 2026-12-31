// useState and useEffect are 'hooks': React features you call inside a component.
import { useEffect, useState } from 'react'
import { api } from './api'

// Styles written as JavaScript objects.
const page = { maxWidth: 340, margin: '40px auto', padding: 16, textAlign: 'left' }
const stack = { display: 'flex', flexDirection: 'column', gap: 10, marginBottom: 16 }
const field = { display: 'block', width: '100%', boxSizing: 'border-box', padding: 8 }

// A component is a function (capitalized) that returns JSX, which looks like HTML.
// The inputs to a component are 'props'. '...props' passes the rest on to <input>.
function Field({ label, ...props }) {
  return (
    <label>
      {label}
      <input style={field} {...props} />
    </label>
  )
}

// Login and sign-up form. It receives two functions from App as props.
function AuthForm({ onUser, run }) {
  // State: a value React remembers. Calling setMode redraws this component.
  const [mode, setMode] = useState('login')
  const registering = mode === 'register'

  // Runs when the form is submitted.
  function submit(e) {
    e.preventDefault()
    const body = Object.fromEntries(new FormData(e.target))
    if (!body.display_name) delete body.display_name // backend uses the username
    run(async () => onUser(await api(mode + '/', { method: 'POST', body })))
  }

  // What to draw. <>...</> groups elements without adding a <div>.
  return (
    <>
      <h2>{registering ? 'Create account' : 'Log in'}</h2>
      <form style={stack} onSubmit={submit}>
        <Field label="Username" name="username" autoComplete="username" required />
        {/* These two fields only appear when signing up. */}
        {registering && (
          <>
            <Field label="Email" name="email" type="email" />
            <Field label="Display name (optional)" name="display_name" />
          </>
        )}
        <Field label="Password" name="password" type="password" required />
        <button>{registering ? 'Create account' : 'Log in'}</button>
      </form>
      {/* Switches between the two modes. */}
      <button type="button" onClick={() => setMode(registering ? 'login' : 'register')}>
        {registering ? 'I already have an account' : 'I need an account'}
      </button>
    </>
  )
}

// Shown when logged in. 'user' is the data Django returned.
function Profile({ user, onUser, run }) {
  // Send the edits with PATCH, then store the updated user.
  function save(e) {
    e.preventDefault()
    const body = Object.fromEntries(new FormData(e.target))
    run(async () => onUser(await api('me/', { method: 'PATCH', body })), 'Profile saved')
  }

  // End the session, then clear the user, which brings back the login form.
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
      {/* defaultValue only pre-fills the box; the browser then tracks what you type. */}
      <form style={stack} onSubmit={save}>
        <Field label="Display name" name="display_name" defaultValue={user.display_name ?? ''} required />
        <Field label="Email" name="email" type="email" defaultValue={user.email} />
        <button>Save changes</button>
      </form>
      <button type="button" onClick={logOut}>Log out</button>
    </>
  )
}

// The top component. It owns the shared state and passes it down.
export default function App() {
  // Who is logged in (null = nobody), whether we're still checking, and any message.
  const [user, setUser] = useState(null)
  const [loading, setLoading] = useState(true)
  const [message, setMessage] = useState('')

  // On page load, ask Django whether we already have a session.
  // Runs after the first draw. The empty [] at the end means 'not again on later redraws'.
  // (In development, Strict Mode runs it twice on purpose.)
  useEffect(() => {
    api('me/')
      .then(setUser)
      .catch((err) => {
        if (err.status !== 403) setMessage(err.message) // 403 just means logged out
      })
      .finally(() => setLoading(false))
  }, [])

  // Shared helper: clear the message, do the action, show success or the error.
  async function run(action, success = '') {
    setMessage('')
    try {
      await action()
      setMessage(success)
    } catch (err) {
      setMessage(err.message)
    }
  }

  // Show a placeholder until the check finishes.
  if (loading) return <p style={page}>Loading…</p>

  return (
    <main style={page}>
      {/* Pick a screen based on state. No manual page updates needed. */}
      {user ? (
        <Profile user={user} onUser={setUser} run={run} />
      ) : (
        <AuthForm onUser={setUser} run={run} />
      )}
      {message && <p role="status" style={{ whiteSpace: 'pre-line' }}>{message}</p>}
    </main>
  )
}