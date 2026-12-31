// Everything to do with lobbies. LobbyArea (at the bottom) holds the state and
// shows either the list of open lobbies or the lobby you are in.
import { useCallback, useEffect, useRef, useState } from 'react'
import { api } from './api'
import Field from './Field'
import { row, stack } from './styles'

const POLL_MS = 2500 // how often to ask Django for changes

// Shown when you are not in a lobby: create one, or join one from the list.
function LobbyBrowser({ lobbies, act }) {
  function create(e) {
    e.preventDefault()
    const body = Object.fromEntries(new FormData(e.target))
    act(() => api('lobbies/', { method: 'POST', body }))
  }

  return (
    <>
      <h2>Create a lobby</h2>
      <form style={stack} onSubmit={create}>
        <Field label="Lobby name" name="name" maxLength={200} required />
        <label>
          Max players{' '}
          <select name="max_players" defaultValue="4">
            <option>2</option>
            <option>3</option>
            <option>4</option>
          </select>
        </label>
        <button>Create lobby</button>
      </form>

      <h2>Open lobbies</h2>
      {lobbies.length === 0 && <p>None right now. Create one!</p>}
      {/* 'key' lets React tell the rows apart when the list changes. */}
      {lobbies.map((lobby) => (
        <div key={lobby.id} style={row}>
          <span>
            {lobby.name} ({lobby.players.length}/{lobby.max_players})
          </span>
          <button
            type="button"
            onClick={() => act(() => api(`lobbies/${lobby.id}/join/`, { method: 'POST' }))}
          >
            Join
          </button>
        </div>
      ))}
    </>
  )
}

// Shown when you are in a lobby. The admin gets extra buttons, but Django
// checks every action too, so hiding a button is only for looks.
function LobbyRoom({ lobby, playerId, act }) {
  const waiting = lobby.status === 'WAITING'
  const canManage = waiting && lobby.admin_id === playerId

  // POST to one of this lobby's endpoints, e.g. send('kick', { player_id: 3 }).
  function send(action, body) {
    act(() => api(`lobbies/${lobby.id}/${action}/`, { method: 'POST', body }))
  }

  return (
    <>
      <h2>{lobby.name}</h2>
      <p>
        {waiting
          ? `Waiting for players (${lobby.players.length}/${lobby.max_players})`
          : `Game #${lobby.game_id} has started. The board isn't built yet.`}
      </p>

      {lobby.players.map((player) => (
        <div key={player.id} style={row}>
          <span>
            {player.display_name}
            {player.id === lobby.admin_id && ' (admin)'}
            {player.id === playerId && ' (you)'}
          </span>
          {canManage && player.id !== playerId && (
            <>
              <button type="button" onClick={() => send('transfer-admin', { player_id: player.id })}>
                Make admin
              </button>
              <button type="button" onClick={() => send('kick', { player_id: player.id })}>
                Kick
              </button>
            </>
          )}
        </div>
      ))}

      <div style={row}>
        {canManage && (
          <button type="button" disabled={lobby.players.length < 2} onClick={() => send('start')}>
            Start game
          </button>
        )}
        <button type="button" onClick={() => send('leave')}>Leave lobby</button>
      </div>
      {waiting && !canManage && <p>Waiting for the admin to start the game.</p>}
    </>
  )
}

// Loads lobby data, keeps it fresh, and picks which screen to show.
export default function LobbyArea({ user, onUser, run }) {
  // The lobby you are in (null = none), the open lobbies, and the loading state.
  const [lobby, setLobby] = useState(null)
  const [lobbies, setLobbies] = useState([])
  const [loading, setLoading] = useState(true)
  const [notice, setNotice] = useState('')
  const [busy, setBusy] = useState(false)

  // Refs remember values without redrawing.
  const latest = useRef(0) // number of the newest request, so older replies can be ignored
  const acting = useRef(false) // true while a button's action is running
  const inLobby = useRef(false) // whether the last reply had us in a lobby

  // Ask Django where we are, then update the screen.
  const refresh = useCallback(async (polling = false) => {
    const id = ++latest.current
    try {
      const { lobby: current } = await api('lobbies/current/')
      const open = current ? [] : await api('lobbies/')
      if (id !== latest.current) return // something newer has happened since
      // Gone without pressing Leave in this tab: most likely kicked.
      const removed = polling && inLobby.current && !current
      if (removed) setNotice('You are no longer in that lobby.')
      else if (current || !polling) setNotice('')
      inLobby.current = Boolean(current)
      setLobby(current)
      setLobbies(open)
      setLoading(false)
    } catch (err) {
      if (id !== latest.current) return
      if (err.status === 403) onUser(null) // session ended: back to the login form
      else setNotice(err.message)
    }
  }, [onUser])

  // Load now, then again every few seconds. The returned function is the cleanup:
  // React calls it when this component goes away, which stops the timer.
  useEffect(() => {
    // oxlint-disable-next-line react/set-state-in-effect -- state is only set after Django replies
    refresh(true)
    const timer = setInterval(() => {
      if (!acting.current) refresh(true)
    }, POLL_MS)
    return () => {
      clearInterval(timer)
      // oxlint-disable-next-line react-hooks/exhaustive-deps -- we want the newest number here
      latest.current++ // ignore any reply still on its way
    }
  }, [refresh])

  // Run a button's action, then refresh. 'run' (from App) shows any error message.
  async function act(action) {
    if (acting.current) return // ignore double-clicks
    acting.current = true
    setBusy(true)
    latest.current++ // ignore a poll that started before this action
    await run(action)
    await refresh()
    acting.current = false
    setBusy(false)
  }

  return (
    // A disabled fieldset disables every button and input inside it.
    <fieldset disabled={busy} style={{ border: 0, margin: 0, padding: 0, minWidth: 0 }}>
      {notice && <p role="status">{notice}</p>}
      {loading ? (
        <p>Loading lobbies…</p>
      ) : lobby ? (
        <LobbyRoom lobby={lobby} playerId={user.player_id} act={act} />
      ) : (
        <LobbyBrowser lobbies={lobbies} act={act} />
      )}
    </fieldset>
  )
}
