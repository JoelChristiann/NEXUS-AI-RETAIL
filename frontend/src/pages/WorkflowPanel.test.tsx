import { render, screen, fireEvent, waitFor } from '@testing-library/react'
import { describe, expect, it, vi } from 'vitest'
import { WorkflowForm } from './WorkflowPanel'
import type { Dataset } from '../types/api'

const dataset = { id: 'ds-1', name: 'penjualan.csv', status: 'validated' } as unknown as Dataset

describe('WorkflowForm', () => {
  it('menolak tujuan yang terlalu pendek dan tidak memanggil onSubmit', async () => {
    const onSubmit = vi.fn().mockResolvedValue(undefined)
    render(<WorkflowForm datasets={[dataset]} busy={false} onSubmit={onSubmit} />)

    fireEvent.change(screen.getByRole('textbox'), { target: { value: 'abc' } })
    fireEvent.click(screen.getByRole('button', { name: /jalankan|mulai|buat/i }))

    expect(await screen.findByText('Tujuan kampanye minimal 5 karakter.')).toBeInTheDocument()
    expect(onSubmit).not.toHaveBeenCalled()
  })

  it('menolak submit tanpa channel terpilih', async () => {
    const onSubmit = vi.fn().mockResolvedValue(undefined)
    render(<WorkflowForm datasets={[dataset]} busy={false} onSubmit={onSubmit} />)

    fireEvent.change(screen.getByRole('textbox'), { target: { value: 'Naikkan penjualan kopi' } })
    fireEvent.click(screen.getByRole('button', { name: 'Instagram' }))
    fireEvent.click(screen.getByRole('button', { name: 'WhatsApp' }))
    fireEvent.click(screen.getByRole('button', { name: /jalankan|mulai|buat/i }))

    expect(await screen.findByText('Pilih minimal satu channel.')).toBeInTheDocument()
    expect(onSubmit).not.toHaveBeenCalled()
  })

  it('mengirim dataset, tujuan, dan channel yang valid', async () => {
    const onSubmit = vi.fn().mockResolvedValue(undefined)
    render(<WorkflowForm datasets={[dataset]} busy={false} onSubmit={onSubmit} />)

    fireEvent.change(screen.getByRole('textbox'), { target: { value: '  Naikkan penjualan kopi  ' } })
    fireEvent.click(screen.getByRole('button', { name: /jalankan|mulai|buat/i }))

    await waitFor(() => expect(onSubmit).toHaveBeenCalledTimes(1))
    expect(onSubmit).toHaveBeenCalledWith({
      dataset_id: 'ds-1',
      goal: 'Naikkan penjualan kopi',
      channels: ['Instagram', 'WhatsApp'],
    })
  })
})
