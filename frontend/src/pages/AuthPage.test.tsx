import { render, screen, fireEvent, waitFor } from '@testing-library/react'
import { describe, expect, it, vi } from 'vitest'
import AuthPage from './AuthPage'
import { api } from '../services/api'

describe('AuthPage', () => {
  it('menampilkan form masuk dengan email dan password', () => {
    render(<AuthPage onAuthenticated={() => {}} />)
    expect(screen.getByPlaceholderText('nama@contoh.com')).toHaveAttribute('type', 'email')
    expect(document.querySelector('input[type="password"]')).not.toBeNull()
  })

  it('memanggil login dengan kredensial yang diisi lalu meneruskan sesi', async () => {
    const login = vi.spyOn(api, 'login').mockResolvedValue({ access_token: 'tok', user: { id: 'u1' } } as never)
    const onAuthenticated = vi.fn()
    render(<AuthPage onAuthenticated={onAuthenticated} />)

    fireEvent.change(screen.getByPlaceholderText('nama@contoh.com'), { target: { value: 'budi@contoh.com' } })
    fireEvent.change(document.querySelector('input[type="password"]') as HTMLInputElement, { target: { value: 'rahasia123' } })
    fireEvent.click(screen.getByRole('button', { name: 'Masuk' }))

    await waitFor(() => expect(onAuthenticated).toHaveBeenCalled())
    expect(login).toHaveBeenCalledWith('budi@contoh.com', 'rahasia123')
  })
})
