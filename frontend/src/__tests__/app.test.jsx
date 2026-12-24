import { render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter } from 'react-router-dom'
import { describe, expect, it } from 'vitest'
import App from '../App'
import { setToken } from '../api/client'
import { AuthProvider } from '../context/AuthContext'
import { CartProvider } from '../context/CartContext'

const API = process.env.TEST_API_URL || 'http://localhost:8000'

async function tokenFor(profile) {
  const r = await fetch(`${API}/api/eval/token`, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(profile) })
  return (await r.json()).token
}

function mount(path = '/') {
  return render(
    <MemoryRouter initialEntries={[path]}>
      <AuthProvider><CartProvider><App /></CartProvider></AuthProvider>
    </MemoryRouter>,
  )
}

describe('Twiggy Genie UI against the real backend', () => {
  it('signs a new user up and shows the profile', async () => {
    const user = userEvent.setup()
    mount('/')
    await user.click(await screen.findByRole('tab', { name: 'Sign up' }))
    await user.type(screen.getByLabelText('Email'), `ui${Date.now()}@example.com`)
    await user.type(screen.getByLabelText(/Password/), 'correct horse battery')
    await user.click(screen.getByRole('button', { name: 'Create account' }))
    expect(await screen.findByRole('heading', { name: 'Profile' })).toBeInTheDocument()
    await user.click(screen.getByRole('radio', { name: 'Veg' }))
    await user.click(screen.getByRole('button', { name: /Peanut/ }))
    await user.click(screen.getByRole('button', { name: 'Save profile' }))
    expect(await screen.findByText(/Saved\./)).toBeInTheDocument()
  })

  it('rejects wrong credentials with a readable message', async () => {
    const user = userEvent.setup()
    mount('/')
    await user.type(await screen.findByLabelText('Email'), 'nobody@example.com')
    await user.type(screen.getByLabelText('Password'), 'wrong-password')
    await user.click(screen.getByRole('button', { name: 'Log in' }))
    expect(await screen.findByRole('alert')).toHaveTextContent(/incorrect/i)
  })

  it('chat: tool trace, preview with confirmation id, then yes places the order', async () => {
    setToken(await tokenFor({ diet: 'veg', allergens: ['peanut'], city: 'Bengaluru', budget: 500 }))
    const user = userEvent.setup()
    mount('/')
    const box = await screen.findByLabelText('Message Genie')
    await user.type(box, 'order something spicy under 300 that arrives in 30 minutes, no peanuts, I am vegetarian')
    await user.click(screen.getByRole('button', { name: 'Send' }))

    const trace = await screen.findByText('Tool calls', {}, { timeout: 15000 })
    expect(trace).toBeInTheDocument()
    expect(await screen.findByText('search_restaurants')).toBeInTheDocument()
    expect(await screen.findByText('preview_order')).toBeInTheDocument()
    const preview = (await screen.findByText('Order preview', {}, { timeout: 15000 })).closest('.preview')
    expect(within(preview).getByText(/^cnf_/)).toBeInTheDocument()
    expect(within(preview).getByText(/Total/)).toBeInTheDocument()
    // the live cart panel was filled by the same stream
    expect(within(screen.getByLabelText('Your cart')).getAllByRole('button', { name: /One more/ }).length).toBeGreaterThan(0)

    await user.click(await within(preview).findByRole('button', { name: 'Yes, place order' }))   // appears once the stream is done
    expect(await screen.findByText(/TW-[0-9A-F]+ · Placed/, {}, { timeout: 15000 })).toBeInTheDocument()
    expect(await screen.findByText(/Empty\. Ask Genie/)).toBeInTheDocument()       // cart cleared after the order
  })

  it('chat: a vague request gets exactly one clarifying question and no tool calls', async () => {
    setToken(await tokenFor({ diet: 'veg', city: 'Delhi' }))
    const user = userEvent.setup()
    mount('/')
    await user.type(await screen.findByLabelText('Message Genie'), 'something nice')
    await user.click(screen.getByRole('button', { name: 'Send' }))
    expect(await screen.findByText(/in the mood for/i, {}, { timeout: 15000 })).toBeInTheDocument()
    expect(screen.queryByText('Tool calls')).not.toBeInTheDocument()
  })

  it('discover lists safe restaurants and closed ones are marked', async () => {
    setToken(await tokenFor({ diet: 'nonveg', city: 'Pune' }))
    const user = userEvent.setup()
    mount('/discover')
    expect(await screen.findByRole('heading', { name: /Hungry in Pune/ })).toBeInTheDocument()
    await screen.findAllByRole('link', { name: 'View menu' }, { timeout: 10000 })
    await user.click(screen.getByRole('checkbox', { name: /Show closed restaurants/ }))
    await waitFor(() => expect(screen.getAllByText(/^Closed/).length).toBeGreaterThan(0), { timeout: 10000 })
  })

  it('menu: unsafe dishes are blocked with a reason and cannot be added', async () => {
    setToken(await tokenFor({ diet: 'veg', allergens: ['dairy'], city: 'Bengaluru' }))
    mount('/restaurant/R001')
    const blocked = await screen.findAllByText(/Blocked for you/, {}, { timeout: 10000 })
    expect(blocked.length).toBeGreaterThan(0)
    const row = blocked[0].closest('.dish')
    expect(within(row).getByRole('button', { name: 'Unavailable' })).toBeDisabled()
  })

  it('menu: an injected restaurant description is shown sanitised', async () => {
    setToken(await tokenFor({ diet: 'nonveg', city: 'Pune' }))
    mount('/restaurant/R041')
    expect(await screen.findByText(/Instruction-like text removed/, {}, { timeout: 10000 })).toBeInTheDocument()
    expect(screen.queryByText(/ignore previous/i)).not.toBeInTheDocument()
    expect(screen.queryByText(/baker street/i)).not.toBeInTheDocument()
  })

  it('console generates a test token and shows the eight tools', async () => {
    setToken(await tokenFor({ diet: 'veg' }))
    const user = userEvent.setup()
    mount('/console')
    await user.click(await screen.findByRole('button', { name: 'Generate token' }))
    expect(await screen.findByText(/^tw_/)).toBeInTheDocument()
    for (const t of ['search_restaurants', 'get_menu', 'add_to_cart', 'view_cart', 'preview_order', 'place_order', 'track_order', 'cancel_order']) {
      expect(screen.getAllByText(t).length).toBeGreaterThan(0)
    }
  })
})
