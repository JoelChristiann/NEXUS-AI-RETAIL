import { render, screen, waitFor } from '@testing-library/react'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import ApprovalCenter from './ApprovalCenter'
import { api } from '../services/api'
import type { Approval } from '../types/api'

function approval(overrides: Partial<Approval>): Approval {
  return {
    id: 'apr-1',
    code: 'APR-010',
    type: 'export_campaign',
    title: 'Ekspor kampanye',
    requested_by: 'Tester',
    approved_by: null,
    status: 'approved',
    risk: 'medium',
    workflow_id: 'wf-1',
    payload: { action: 'export_campaign' },
    payload_intact: true,
    executable: true,
    executed: false,
    expires_at: null,
    decided_at: null,
    created_at: '2026-12-19T10:00:00Z',
    ...overrides,
  } as Approval
}

function mockList(items: Approval[]) {
  vi.spyOn(api, 'listApprovals').mockResolvedValue({ items } as never)
}

describe('ApprovalCenter: tombol ekspor', () => {
  beforeEach(() => {
    vi.restoreAllMocks()
  })

  it('tidak menampilkan tombol ekspor untuk approval yang masih menunggu', async () => {
    mockList([approval({ status: 'pending', executable: false })])
    render(<ApprovalCenter onChanged={() => {}} />)

    await screen.findByText('APR-010')
    expect(screen.queryByRole('button', { name: /Jalankan ekspor|Unduh ulang/ })).not.toBeInTheDocument()
  })

  it('menonaktifkan ekspor saat payload sudah berubah', async () => {
    mockList([approval({ payload_intact: false })])
    render(<ApprovalCenter onChanged={() => {}} />)

    const button = await screen.findByRole('button', { name: /Jalankan ekspor/ })
    expect(button).toBeDisabled()
  })

  it('mengaktifkan ekspor untuk approval yang disetujui dan utuh', async () => {
    mockList([approval({})])
    render(<ApprovalCenter onChanged={() => {}} />)

    const button = await screen.findByRole('button', { name: /Jalankan ekspor/ })
    await waitFor(() => expect(button).toBeEnabled())
  })
})
