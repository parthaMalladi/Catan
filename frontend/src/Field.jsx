import { field } from './styles'

// A component is a function (capitalized) that returns JSX, which looks like HTML.
// The inputs to a component are 'props'. '...props' passes the rest on to <input>.
export default function Field({ label, ...props }) {
  return (
    <label>
      {label}
      <input style={field} {...props} />
    </label>
  )
}
