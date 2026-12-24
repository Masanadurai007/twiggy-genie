import { ALLERGENS, DIETS } from '../../utils/constants'

export function DietPicker({ value, onChange }) {
  return (
    <div className="chips" role="radiogroup" aria-label="Diet">
      {DIETS.map((d) => (
        <button type="button" key={d.value} role="radio" aria-checked={value === d.value} className={'pill big' + (value === d.value ? ' mint' : '')} onClick={() => onChange(d.value)}>{d.label}</button>
      ))}
    </div>
  )
}

export function AllergenPicker({ value, onChange }) {
  const toggle = (a) => onChange(value.includes(a) ? value.filter((x) => x !== a) : [...value, a])
  return (
    <div className="chips" role="group" aria-label="Allergens">
      {ALLERGENS.map((a) => {
        const on = value.includes(a.value)
        return <button type="button" key={a.value} aria-pressed={on} className={'pill big' + (on ? ' chili' : '')} onClick={() => toggle(a.value)}>{a.label}{on ? ' ✓' : ''}</button>
      })}
    </div>
  )
}
