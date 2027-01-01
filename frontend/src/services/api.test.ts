import { afterEach, describe, expect, it, vi } from 'vitest'
import { api, SESSION_EXPIRED_EVENT, formatCurrency, tokenStore } from './api'

afterEach(() => {
  vi.restoreAllMocks()
})

describe('tokenStore', () => {
  it('menyimpan, membaca, dan menghapus token', () => {
    expect(tokenStore.get()).toBeNull()
    tokenStore.set('token-uji')
    expect(tokenStore.get()).toBe('token-uji')
    tokenStore.clear()
    expect(tokenStore.get()).toBeNull()
  })
})

describe('request handling', () => {
  it('mengirim header Authorization saat token tersedia', async () => {
    tokenStore.set('token-uji')
    const fetchMock = vi.fn().mockResolvedValue(new Response(JSON.stringify({ total_revenue: 0 }), { status: 200 }))
    vi.stubGlobal('fetch', fetchMock)

    await api.dashboard()

    const headers = fetchMock.mock.calls[0][1].headers as Headers
    expect(headers.get('Authorization')).toBe('Bearer token-uji')
    vi.unstubAllGlobals()
  })

  it('401 menghapus token dan memberi sinyal sesi berakhir', async () => {
    tokenStore.set('token-kedaluwarsa')
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(new Response(JSON.stringify({ detail: 'Sesi habis' }), { status: 401 })))
    const listener = vi.fn()
    window.addEventListener(SESSION_EXPIRED_EVENT, listener)

    await expect(api.dashboard()).rejects.toThrow('Sesi habis')

    expect(tokenStore.get()).toBeNull()
    expect(listener).toHaveBeenCalledTimes(1)
    window.removeEventListener(SESSION_EXPIRED_EVENT, listener)
    vi.unstubAllGlobals()
  })

  it('401 pada endpoint login tidak menghapus sesi', async () => {
    tokenStore.set('token-tetap')
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(new Response(JSON.stringify({ detail: 'Email salah' }), { status: 401 })))

    await expect(api.login('a@b.co', 'salah')).rejects.toThrow('Email salah')

    expect(tokenStore.get()).toBe('token-tetap')
    vi.unstubAllGlobals()
  })
})

describe('formatters', () => {
  it('memformat rupiah tanpa desimal', () => {
    expect(formatCurrency(103750000)).toMatch(/103\.750\.000/)
  })
})
